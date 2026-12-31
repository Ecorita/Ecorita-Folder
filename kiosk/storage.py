"""주문 저장: SQLite 라는 파일 하나짜리 데이터베이스에 주문을 기록합니다. (파이썬에 기본 포함)

저장된 주문을 보려면 터미널에서:  python storage.py
"""
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

# __file__ 은 이 파일의 위치입니다. 어디서 실행해도 항상 kiosk/data/orders.db 에 저장됩니다.
DB_PATH = Path(__file__).parent / "data" / "orders.db"

# 주문 1건에 음료가 여러 개일 수 있으므로 표를 나눕니다. order_id 로 서로 연결합니다.
# IF NOT EXISTS: 표가 없을 때만 만들기 때문에, 예전에 저장한 주문은 그대로 남습니다.
# CHECK (balance >= 0): 상품권 잔액이 마이너스가 되려 하면 DB 가 막아 줍니다.
CREATE_TABLES = """
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY, day TEXT, time TEXT, number INTEGER,
    place TEXT, method TEXT, total INTEGER
);
CREATE TABLE IF NOT EXISTS order_items (
    order_id INTEGER REFERENCES orders(id), name TEXT, options TEXT, price INTEGER, qty INTEGER
);
CREATE TABLE IF NOT EXISTS payments (
    order_id INTEGER REFERENCES orders(id), voucher TEXT, voucher_used INTEGER,
    paid INTEGER, phone TEXT, point INTEGER
);
CREATE TABLE IF NOT EXISTS vouchers (code TEXT PRIMARY KEY, balance INTEGER CHECK (balance >= 0));
CREATE TABLE IF NOT EXISTS points (phone TEXT PRIMARY KEY, point INTEGER);
"""

# 연습용 상품권 {번호: 잔액}. 이미 있는 번호는 다시 넣지 않으므로, 쓴 금액이 되살아나지 않습니다.
DEMO_VOUCHERS = {"000000000001": 10000, "000000000002": 20000, "000000000003": 0}


def connect(path):
    path.parent.mkdir(parents=True, exist_ok=True)  # data 폴더가 없으면 만듭니다.
    db = sqlite3.connect(path)
    db.executescript(CREATE_TABLES)
    with db:
        db.executemany("INSERT OR IGNORE INTO vouchers VALUES (?, ?)", DEMO_VOUCHERS.items())
    return db


def voucher_balance(code, path=DB_PATH):
    """상품권 잔액을 돌려줍니다. 없는 번호면 None 입니다."""
    with closing(connect(path)) as db:
        found = db.execute("SELECT balance FROM vouchers WHERE code = ?", (code,)).fetchone()
    return found[0] if found else None


def save_order(cart, place, payment, path=DB_PATH):
    """주문을 저장하고 대기번호를 돌려줍니다. 번호는 날마다 1번부터 다시 시작합니다.

    상품권 차감과 포인트 적립도 여기서 함께 합니다. 하나라도 실패하면 전부 취소됩니다.
    """
    day, time = datetime.now().strftime("%Y-%m-%d %H:%M:%S").split()
    # closing: 끝나면 DB 를 닫습니다.  with db: 중간에 오류가 나면 저장을 전부 취소합니다.
    with closing(connect(path)) as db, db:
        # 값은 문자열에 직접 넣지 말고 ? 로 넘깁니다. (SQL 인젝션이라는 해킹을 막는 습관)
        number = db.execute("SELECT COUNT(*) + 1 FROM orders WHERE day = ?", (day,)).fetchone()[0]
        order_id = db.execute(
            "INSERT INTO orders (day, time, number, place, method, total) VALUES (?, ?, ?, ?, ?, ?)",
            (day, time, number, place, payment.summary, cart.total),
        ).lastrowid
        # executemany: 같은 명령을 음료 개수만큼 반복합니다.
        db.executemany(
            "INSERT INTO order_items VALUES (?, ?, ?, ?, ?)",
            [(order_id, i.menu.name, i.options, i.price, qty) for i, qty in cart.items.items()],
        )
        db.execute(
            "INSERT INTO payments VALUES (?, ?, ?, ?, ?, ?)",
            (order_id, payment.voucher, payment.voucher_used, payment.remain, payment.phone, payment.point),
        )
        db.execute("UPDATE vouchers SET balance = balance - ? WHERE code = ?",
                   (payment.voucher_used, payment.voucher))
        if payment.point:
            # 처음 온 번호면 새로 넣고, 이미 있는 번호면(ON CONFLICT) 포인트를 더합니다.
            db.execute(
                "INSERT INTO points VALUES (?, ?) ON CONFLICT (phone) DO UPDATE SET point = point + excluded.point",
                (payment.phone, payment.point),
            )
    return number


def print_orders(path=DB_PATH):
    """저장된 주문을 터미널에 출력합니다."""
    with closing(connect(path)) as db:
        for order_id, day, time, number, place, method, total in db.execute("SELECT * FROM orders"):
            print(f"[{day} {time}] {number}번 {place} {method} {total:,}원")
            rows = db.execute("SELECT name, options, qty FROM order_items WHERE order_id = ?", (order_id,))
            for name, options, qty in rows:
                print(f"    - {name} ({options}) x {qty}")


# 이 파일을 "직접" 실행했을 때만 동작합니다. 다른 파일에서 import 할 때는 실행되지 않습니다.
if __name__ == "__main__":
    print_orders()
