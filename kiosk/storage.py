"""주문 저장: SQLite 라는 파일 하나짜리 데이터베이스에 주문을 기록합니다. (파이썬에 기본 포함)

저장된 주문을 보려면 터미널에서:  python storage.py
"""
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

# __file__ 은 이 파일의 위치입니다. 어디서 실행해도 항상 kiosk/data/orders.db 에 저장됩니다.
DB_PATH = Path(__file__).parent / "data" / "orders.db"

# 주문 1건에 음료가 여러 개일 수 있으므로 표를 두 개로 나눕니다. order_id 로 서로 연결합니다.
CREATE_TABLES = """
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY, day TEXT, time TEXT, number INTEGER,
    place TEXT, method TEXT, total INTEGER
);
CREATE TABLE IF NOT EXISTS order_items (
    order_id INTEGER REFERENCES orders(id), name TEXT, options TEXT, price INTEGER, qty INTEGER
);
"""


def connect(path):
    path.parent.mkdir(parents=True, exist_ok=True)  # data 폴더가 없으면 만듭니다.
    db = sqlite3.connect(path)
    db.executescript(CREATE_TABLES)
    return db


def save_order(cart, place, method, path=DB_PATH):
    """주문을 저장하고 주문번호를 돌려줍니다. 번호는 날마다 1번부터 다시 시작합니다."""
    day, time = datetime.now().strftime("%Y-%m-%d %H:%M:%S").split()
    # closing: 끝나면 DB 를 닫습니다.  with db: 중간에 오류가 나면 저장을 전부 취소합니다.
    with closing(connect(path)) as db, db:
        # 값은 문자열에 직접 넣지 말고 ? 로 넘깁니다. (SQL 인젝션이라는 해킹을 막는 습관)
        number = db.execute("SELECT COUNT(*) + 1 FROM orders WHERE day = ?", (day,)).fetchone()[0]
        order_id = db.execute(
            "INSERT INTO orders (day, time, number, place, method, total) VALUES (?, ?, ?, ?, ?, ?)",
            (day, time, number, place, method, cart.total),
        ).lastrowid
        # executemany: 같은 명령을 음료 개수만큼 반복합니다.
        db.executemany(
            "INSERT INTO order_items VALUES (?, ?, ?, ?, ?)",
            [(order_id, i.menu.name, i.options, i.price, qty) for i, qty in cart.items.items()],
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
