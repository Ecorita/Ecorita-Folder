"""자동 테스트: 코드를 고친 뒤에도 계산과 저장이 맞는지 확인합니다.

실행(kiosk 폴더에서):  python -m unittest -v
"""
import tempfile
import unittest
from pathlib import Path

from cart import Cart, Item
from menu import MENUS
from storage import save_order

AMERICANO = MENUS[0]  # 2,000원


class KioskTests(unittest.TestCase):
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

    def test_item_disappears_at_zero(self):
        self.cart.change(self.ice, 1)
        self.cart.change(self.ice, -1)
        self.assertEqual(self.cart.items, {})

    def test_order_number_increases(self):
        self.cart.change(self.ice, 1)
        with tempfile.TemporaryDirectory() as folder:  # 진짜 주문 파일 대신 임시 폴더를 씁니다.
            path = Path(folder) / "orders.db"
            numbers = [save_order(self.cart, "매장", "카드", path) for _ in range(2)]
        self.assertEqual(numbers, [1, 2])


if __name__ == "__main__":
    unittest.main()
