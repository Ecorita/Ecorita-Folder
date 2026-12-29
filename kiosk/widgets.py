"""여러 화면에서 반복해서 쓰는 작은 부품들. 같은 코드를 두 번 쓰지 않으려고 함수로 모아 두었습니다."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QWidget


def won(price):
    """3500 -> '3,500원'"""
    return f"{price:,}원"


def label(text="", kind="", center=False):
    widget = QLabel(text)
    widget.setProperty("kind", kind)  # style.py 의 [kind="..."] 디자인과 연결됩니다.
    widget.setWordWrap(True)          # 글이 길면 자동으로 줄을 바꿉니다.
    if center:
        widget.setAlignment(Qt.AlignCenter)
    return widget


def button(text, on_click, kind="", checkable=False):
    """on_click 에는 '눌렀을 때 실행할 함수'를 넣습니다. 괄호 없이 함수 이름만 넘겨야 합니다."""
    widget = QPushButton(text)
    widget.setProperty("kind", kind)
    widget.setCheckable(checkable)         # True 면 눌린 상태가 유지됩니다. (예: HOT/ICE 선택)
    widget.setAutoExclusive(checkable)     # 같은 묶음에서 하나만 선택되게 합니다.
    # clicked 는 눌림 여부(True/False)를 함께 보내는데, 우리는 필요 없으므로 _ 로 받아서 버립니다.
    widget.clicked.connect(lambda _: on_click())
    return widget


def row(*widgets):
    """위젯들을 가로 한 줄로 묶습니다. *widgets 는 개수 제한 없이 받는다는 뜻입니다."""
    box = QWidget()
    layout = QHBoxLayout(box)
    layout.setContentsMargins(0, 0, 0, 0)
    for widget in widgets:
        layout.addWidget(widget)
    return box


def stepper(value, on_minus, on_plus):
    """[-] 2 [+] 모양의 수량 조절 부품"""
    number = label(str(value), center=True)
    number.setMinimumWidth(30)
    box = row(button("−", on_minus, "step"), number, button("+", on_plus, "step"))
    box.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
    return box


def clear(layout):
    """레이아웃 안의 위젯을 모두 지웁니다. 목록을 새로 그리기 전에 사용합니다."""
    while layout.count():
        layout.takeAt(0).widget().deleteLater()
