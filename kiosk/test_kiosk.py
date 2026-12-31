"""자동 테스트: 코드를 고친 뒤에도 계산과 저장이 맞는지 확인합니다.

실행(kiosk 폴더에서):  python -m unittest -v
"""
import sqlite3
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from cart import Cart, Item
from menu import MENUS
from payment import Payment, approve, hyphen, is_demo_phone, split_payment
from printer import WIDTH, order_sheet, receipt, size
from storage import connect, save_order, voucher_balance

AMERICANO = MENUS[0]  # 2,000원
VOUCHER = "000000000001"  # 잔액 10,000원
PHONE = "01000000000"


class CartTests(unittest.TestCase):
    def setUp(self):  # 각 테스트가 시작되기 전에 매번 실행됩니다.
        self.cart = Cart()
        self.ice = Item(AMERICANO, "ICE")

    def test_same_item_is_merged(self):
        self.cart.change(self.ice, 1)
        self.cart.change(Item(AMERICANO, "ICE"), 2)
        self.assertEqual(self.cart.items, {self.ice: 3})

    def test_total_includes_shots(self):
        self.cart.change(self.ice, 1)                       # 2,000원
        self.cart.change(Item(AMERICANO, "HOT", shots=2), 2)  # (2,000 + 1,000) x 2 = 6,000원
        self.assertEqual((self.cart.total, self.cart.count), (8000, 3))

    def test_size_and_syrup(self):
        item = Item(AMERICANO, "HOT", shots=1, syrups=2, large=True)
        self.assertEqual(item.price, 2000 + 500 + 1000 + 500)
        self.assertEqual(item.options, "HOT / 큰 사이즈 / 샷 1 / 시럽 2")

    def test_item_disappears_at_zero(self):
        self.cart.change(self.ice, 1)
        self.cart.change(self.ice, -1)
        self.assertEqual(self.cart.items, {})


class PaymentTests(unittest.TestCase):
    def test_split_payment(self):  # 포트폴리오 8장의 표와 같은 값
        self.assertEqual(split_payment(12600), (0, 12600, 630))
        self.assertEqual(split_payment(12600, 10000), (10000, 2600, 130))
        self.assertEqual(split_payment(12600, 20000), (12600, 0, 0))

    def test_no_phone_no_point(self):
        self.assertEqual(Payment(12600).point, 0)
        self.assertEqual(Payment(12600, phone=PHONE).point, 630)

    def test_approve(self):
        self.assertTrue(approve(1000))
        self.assertFalse(approve(1000, fail=True))

    def test_only_demo_phone(self):
        self.assertTrue(is_demo_phone(PHONE))
        self.assertFalse(is_demo_phone("0100000000"))   # 10자리
        self.assertFalse(is_demo_phone("01012345678"))  # 진짜일 수 있는 번호
        self.assertEqual(hyphen(PHONE, 3), "010-0000-0000")


class StorageTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()  # 진짜 주문 파일 대신 임시 폴더를 씁니다.
        self.addCleanup(folder.cleanup)         # 테스트가 끝나면 임시 폴더를 지웁니다.
        self.path = Path(folder.name) / "orders.db"
        self.cart = Cart()
        self.cart.change(Item(AMERICANO, "ICE"), 6)  # 12,000원

    def points(self):
        db = connect(self.path)
        rows = db.execute("SELECT phone, point FROM points").fetchall()
        db.close()
        return rows

    def test_order_number_increases(self):
        numbers = [save_order(self.cart, "매장", Payment(12000, method="카드결제"), self.path) for _ in range(2)]
        self.assertEqual(numbers, [1, 2])

    def test_voucher_and_points_are_saved(self):
        save_order(self.cart, "매장", Payment(12000, PHONE, VOUCHER, 10000, "카드결제"), self.path)
        save_order(self.cart, "매장", Payment(12000, PHONE, method="카드결제"), self.path)
        self.assertEqual(voucher_balance(VOUCHER, self.path), 0)
        self.assertEqual(self.points(), [(PHONE, 100 + 600)])

    def test_everything_is_cancelled_on_error(self):
        # 잔액보다 많이 쓰려고 하면 DB 가 막고, 주문도 함께 취소되어야 합니다.
        with self.assertRaises(sqlite3.IntegrityError):
            save_order(self.cart, "매장", Payment(12000, PHONE, VOUCHER, 12000), self.path)
        self.assertEqual(voucher_balance(VOUCHER, self.path), 10000)
        self.assertEqual(self.points(), [])
        self.assertEqual(save_order(self.cart, "매장", Payment(12000, method="카드결제"), self.path), 1)

    def test_unknown_voucher(self):
        self.assertIsNone(voucher_balance("999999999999", self.path))


class PrinterTests(unittest.TestCase):
    def test_papers(self):
        cart = Cart()
        cart.change(Item(AMERICANO, "HOT", shots=1), 2)
        paper = receipt(7, "포장", cart, Payment(5000, method="카드결제"), datetime(2027, 1, 11, 14, 30))
        self.assertIn("5,000원", paper)
        self.assertNotIn("모바일상품권", paper)  # 쓰지 않은 항목은 나오지 않습니다.
        self.assertTrue(all(size(line) <= WIDTH for line in paper.splitlines()))
        self.assertNotIn("원", order_sheet(7, "포장", cart))  # 주문서에는 금액이 없습니다.


if __name__ == "__main__":
    unittest.main()
