"""여러 화면에서 반복해서 쓰는 작은 부품들. 같은 코드를 두 번 쓰지 않으려고 함수로 모아 두었습니다."""
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QToolButton,
                               QVBoxLayout, QWidget)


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


def picture(menu):
    """메뉴 사진을 불러옵니다. 사진 파일이 없는 메뉴는 이모지를 그림으로 그려서 대신 씁니다."""
    if menu.image.exists():
        return QPixmap(str(menu.image))
    drawing = QPixmap(190, 314)  # 사진과 같은 크기의 빈 도화지
    drawing.fill(Qt.transparent)
    painter = QPainter(drawing)
    font = QFont()
    font.setPixelSize(120)
    painter.setFont(font)
    painter.drawText(drawing.rect(), Qt.AlignCenter, menu.emoji)
    painter.end()  # 다 그렸으면 꼭 끝내야 합니다.
    return drawing


def sharp(pixmap, height):
    """그림을 height 높이로 줄입니다. 2배 화면에서도 흐려지지 않게 픽셀은 두 배로 남겨 둡니다."""
    pixmap = pixmap.scaledToHeight(height * 2, Qt.SmoothTransformation)
    pixmap.setDevicePixelRatio(2)
    return pixmap


def menu_card(menu, on_click):
    """사진 아래에 이름과 가격이 있는 메뉴 버튼. QToolButton 은 그림을 글자 위에 놓을 수 있습니다."""
    card = QToolButton()
    card.setText(f"{menu.name}\n{won(menu.price)}")
    card.setIcon(QIcon(picture(menu)))
    card.setIconSize(QSize(62, 102))
    card.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
    card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    card.clicked.connect(lambda _: on_click())
    return card


def image_button(on_click, kind, *parts):
    """그림과 글자를 여러 줄로 담은 큰 버튼. parts 는 label 같은 위젯들입니다."""
    widget = button("", on_click, kind)
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(4, 4, 4, 4)
    layout.setSpacing(4)
    layout.setAlignment(Qt.AlignCenter)
    for part in parts:
        # 글자나 그림을 눌러도 아래에 있는 버튼이 눌리도록, 클릭을 그대로 통과시킵니다.
        part.setAttribute(Qt.WA_TransparentForMouseEvents)
        layout.addWidget(part)
    return widget


def row(*widgets):
    """위젯들을 가로 한 줄로 묶습니다. *widgets 는 개수 제한 없이 받는다는 뜻입니다."""
    box = QWidget()
    layout = QHBoxLayout(box)
    layout.setContentsMargins(0, 0, 0, 0)
    for widget in widgets:
        layout.addWidget(widget)
    return box


def header(on_back=None, on_home=None):
    """맨 위 보라색 줄. 함수를 넣어 주면 [이전]과 [홈] 버튼이 생깁니다."""
    parts = [label("CAFE PY", "logo", center=True)]
    if on_back:
        parts = [button("‹ 이전", on_back, "nav"), *parts, button("홈", on_home, "nav")]
    box = row(*parts)
    box.setObjectName("header")
    box.setAttribute(Qt.WA_StyledBackground)
    box.layout().setStretch(len(parts) // 2, 1)  # 가운데 글자가 남는 자리를 모두 차지합니다.
    return box


def stepper(value, on_minus, on_plus):
    """[-] 2 [+] 모양의 수량 조절 부품"""
    number = label(str(value), center=True)
    number.setMinimumWidth(30)
    box = row(button("−", on_minus, "step"), number, button("+", on_plus, "step"))
    box.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
    return box


def keypad(on_key, on_confirm):
    """숫자판과 확인 버튼을 만들어 (숫자판, 확인 버튼) 두 개를 돌려줍니다."""
    box = QWidget()
    grid = QGridLayout(box)
    grid.setContentsMargins(0, 0, 0, 0)
    for i, key in enumerate([*"123456789", "지움", "0"]):  # [*"123"] 은 ["1", "2", "3"] 과 같습니다.
        grid.addWidget(button(key, lambda key=key: on_key(key), "key"), i // 3, i % 3)
    confirm = button("확인", on_confirm, "main")
    grid.addWidget(confirm, 3, 2)
    return box, confirm


def clear(layout):
    """레이아웃 안의 위젯을 모두 지웁니다. 목록을 새로 그리기 전에 사용합니다."""
    while layout.count():
        layout.takeAt(0).widget().deleteLater()


class Popup(QWidget):
    """화면 전체를 어둡게 덮고 가운데에 안내 상자를 띄웁니다. 덮여 있는 동안 뒤쪽 버튼은 눌리지 않습니다."""

    def __init__(self, parent):
        super().__init__(parent, objectName="shade")
        self.setAttribute(Qt.WA_StyledBackground)
        box = QWidget(objectName="popup")
        self.box = QVBoxLayout(box)
        self.box.setContentsMargins(24, 28, 24, 24)
        self.box.setSpacing(14)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(40, 0, 40, 0)
        outer.addStretch()
        outer.addWidget(box)
        outer.addStretch()
        self.hide()

    def open(self, title, text, *buttons):
        """buttons 는 (글자, 눌렀을 때 할 일, 디자인) 묶음입니다. 할 일이 None 이면 닫기만 합니다."""
        clear(self.box)
        self.box.addWidget(label(title, "title", center=True))
        self.box.addWidget(label(text, center=True))
        for name, action, kind in buttons:
            self.box.addWidget(button(name, lambda action=action: self.close_and(action), kind))
        self.setGeometry(self.parent().rect())
        self.show()
        self.raise_()  # 다른 화면보다 앞으로 가져옵니다.

    def close_and(self, action):
        self.hide()
        if action:
            action()
