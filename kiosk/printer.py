"""영수증과 주문서: 실제 프린터 대신 화면에 보여 줄 글을 만들고 파일(data/prints)로 저장합니다."""
from datetime import datetime
from pathlib import Path
from unicodedata import east_asian_width

PRINT_DIR = Path(__file__).parent / "data" / "prints"
WIDTH = 34  # 종이 한 줄의 너비 (한글은 2칸, 영어와 숫자는 1칸)
LINE = "-" * WIDTH


def size(text):
    """글자가 차지하는 칸 수. 한글처럼 넓은 글자(W, F)는 2칸으로 셉니다."""
    return sum(2 if east_asian_width(char) in "WF" else 1 for char in text)


def two(left, right):
    """왼쪽 글은 왼쪽 끝에, 오른쪽 글은 오른쪽 끝에 붙인 한 줄"""
    return left + " " * max(1, WIDTH - size(left) - size(right)) + right


def center(text):
    return " " * ((WIDTH - size(text)) // 2) + text


def receipt(number, place, cart, payment, now):
    """영수증: 금액과 결제 내역이 들어갑니다."""
    lines = [center("영수증"), center("CAFE PY"), "",
             two("주문일시", f"{now:%Y-%m-%d %H:%M}"), two("대기번호", f"{number} ({place})"), LINE]
    for item, qty in cart.items.items():
        lines += [two(f"{item.menu.name} x {qty}", f"{item.price * qty:,}"), f"  └ {item.options}"]
    lines += [LINE, two("합계", f"{payment.total:,}원")]
    # 쓰지 않은 항목(0원)은 줄을 만들지 않습니다.
    if payment.voucher_used:
        lines.append(two("모바일상품권", f"{payment.voucher_used:,}원"))
    if payment.remain:
        lines.append(two(payment.method, f"{payment.remain:,}원"))
    if payment.phone:
        lines.append(two("적립 포인트", f"{payment.point:,}P"))
    return "\n".join(lines + [LINE, center("모의 결제 영수증입니다.")])


def order_sheet(number, place, cart):
    """주문서: 만드는 사람이 보는 종이라서 금액이 없습니다."""
    lines = [center("주문서"), center(f"대기번호 {number}"), center(place), LINE, two("상품명", "수량")]
    for item, qty in cart.items.items():
        lines += [two(item.menu.name, str(qty)), f"  └ {item.options}"]
    return "\n".join(lines + [LINE, center("주문하신 메뉴를"), center("정성껏 준비 중입니다.")])


def print_out(number, place, cart, payment, with_receipt, folder=PRINT_DIR):
    """주문서(와 영수증)를 파일로 저장하고, 화면에 보여 줄 글을 돌려줍니다."""
    now = datetime.now()
    papers = {"주문서": order_sheet(number, place, cart)}
    if with_receipt:
        papers = {"영수증": receipt(number, place, cart, payment, now), **papers}  # 영수증을 앞에 놓습니다.
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in papers.items():
        (folder / f"{now:%Y%m%d}_{number:03}_{name}.txt").write_text(text, encoding="utf-8")
    return "\n\n".join(papers.values())
