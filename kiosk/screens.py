"""손님이 보는 화면 6개. 화면 하나가 클래스 하나입니다.

순서:  Start(시작) → Place(매장/포장) → MenuBoard(메뉴+장바구니) ⇄ Option(옵션) → Pay(결제) → Done(주문번호)

모든 화면은 kiosk 를 받아 둡니다. kiosk 는 main.py 의 Kiosk 로, 화면 이동과 장바구니를 맡고 있습니다.
refresh() 는 화면이 나타날 때마다 Kiosk 가 불러 줍니다. 최신 내용으로 다시 그리는 곳입니다.
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

from cart import Item
from menu import CATEGORIES, MENUS, SHOT_PRICE
from widgets import button, clear, label, row, stepper, won

# 매장과 포장은 안내 문구가 다르므로 두 가지를 모두 준비합니다. {장소: (주문할 때, 주문 후)}
NOTICES = {
    "매장": ("매장에서는 다회용 컵에 담아 드립니다.", "번호가 불리면 픽업대에서 받아 주세요.\n다 드신 컵은 반납대에 놓아 주세요."),
    "포장": ("포장은 일회용 컵에 담아 드립니다.", "번호가 불리면 픽업대에서 받아 주세요.\n캐리어가 필요하면 직원에게 말씀해 주세요."),
}


class Screen(QWidget):
    """모든 화면의 공통 부모. 아래 화면들은 이 클래스를 상속받아 겹치는 코드를 줄입니다."""

    def __init__(self, kiosk):
        super().__init__()
        self.setObjectName("page")
        self.setAttribute(Qt.WA_StyledBackground)  # style.py 의 배경색이 칠해지게 합니다.
        self.kiosk = kiosk
        self.box = QVBoxLayout(self)  # 위젯을 위에서 아래로 쌓는 상자
        self.build()

    def build(self):
        """화면을 처음 한 번 만듭니다. 자식 클래스에서 내용을 채웁니다."""

    def refresh(self):
        """화면이 나타날 때마다 실행됩니다. 필요한 화면만 내용을 채웁니다."""

    def add(self, *widgets):
        for widget in widgets:
            self.box.addWidget(widget)

    def add_list(self, layout_class, stretch):
        """스크롤되는 목록 칸을 만들고, 그 안의 레이아웃을 돌려줍니다."""
        inner = QWidget(objectName="list")
        layout = layout_class(inner)
        layout.setAlignment(Qt.AlignTop)
        area = QScrollArea(widgetResizable=True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        area.setWidget(inner)
        self.box.addWidget(area, stretch)  # stretch: 남는 공간을 나눠 갖는 비율
        return layout


class Start(Screen):
    def build(self):
        self.box.setContentsMargins(0, 0, 0, 0)
        start = button("THE VENTI\n\n화면을 터치해 주세요", lambda: self.kiosk.go("place"), "start")
        start.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)  # 화면 전체를 버튼으로 채웁니다.
        self.add(start)


class Place(Screen):
    def build(self):
        self.box.addStretch()  # 빈 공간. 위아래에 넣으면 내용이 가운데로 옵니다.
        self.add(label("어디서 드시나요?", "title", center=True))
        for place, (notice, _) in NOTICES.items():
            # place=place: 반복문이 돌 때의 값을 기억해 둡니다. 빼면 모든 버튼이 마지막 값("포장")이 됩니다.
            self.add(button(place, lambda place=place: self.choose(place), "big"),
                     label(notice, "small", center=True))
        self.box.addStretch()
        self.add(button("처음으로", self.kiosk.reset))

    def choose(self, place):
        self.kiosk.place = place
        self.kiosk.go("menu")


class MenuBoard(Screen):
    """위: 로고와 카테고리 / 가운데: 메뉴 / 아래: 장바구니"""

    def build(self):
        self.add(label("THE VENTI", "logo", center=True))
        # 카테고리마다 버튼을 하나씩 만듭니다. [ ... for ... ] 는 반복문으로 리스트를 만드는 짧은 문법입니다.
        self.tabs = [button(c, lambda c=c: self.show_category(c), checkable=True) for c in CATEGORIES]
        self.add(row(*self.tabs))  # * 는 리스트를 풀어서 하나씩 넘깁니다.
        self.grid = self.add_list(QGridLayout, stretch=3)  # 메뉴 3 : 장바구니 2 비율
        self.add(label("※ 표시된 가격은 연습용 예시 가격입니다.", "small"))
        self.summary = label()
        self.add(self.summary)
        self.cart_list = self.add_list(QVBoxLayout, stretch=2)
        self.pay = button("", lambda: self.kiosk.go("pay"), "main")
        self.add(row(button("처음으로", self.kiosk.reset), button("전체 삭제", self.clear_cart)), self.pay)

    def show_category(self, category):
        clear(self.grid)
        menus = [menu for menu in MENUS if menu.category == category]
        for i, menu in enumerate(menus):  # enumerate: 번호(0, 1, 2...)와 값을 함께 꺼냅니다.
            text = f"{menu.emoji}\n{menu.name}\n{won(menu.price)}"
            card = button(text, lambda menu=menu: self.kiosk.choose_menu(menu), "menu")
            self.grid.addWidget(card, i // 3, i % 3)  # 한 줄에 3개: 몫이 행, 나머지가 열

    def start_new(self):
        """새 손님을 위해 첫 번째 카테고리로 되돌립니다."""
        self.tabs[0].click()

    def refresh(self):
        cart = self.kiosk.cart
        clear(self.cart_list)
        for item, qty in cart.items.items():
            self.cart_list.addWidget(row(
                label(f"{item.menu.name} ({item.options})\n{won(item.price * qty)}"),
                stepper(qty, lambda item=item: self.change(item, -1), lambda item=item: self.change(item, 1)),
            ))
        self.summary.setText(f"🛒 {self.kiosk.place} 주문 · {cart.count}개")
        self.pay.setText(f"{won(cart.total)} 결제하기" if cart.count else "메뉴를 골라 주세요")
        self.pay.setEnabled(cart.count > 0)  # 장바구니가 비어 있으면 결제 버튼을 잠급니다.

    def change(self, item, amount):
        self.kiosk.cart.change(item, amount)
        self.refresh()

    def clear_cart(self):
        self.kiosk.cart.clear()
        self.refresh()


class Option(Screen):
    def build(self):
        # 메뉴마다 고를 수 있는 옵션이 달라서, 내용은 refresh() 에서 매번 새로 그립니다.
        self.content = self.add_list(QVBoxLayout, stretch=1)
        self.content.setSpacing(16)
        self.add_button = button("", self.add_to_cart, "main")
        self.add(self.add_button, button("취소", lambda: self.kiosk.go("menu")))

    def open(self, menu):
        """새 메뉴를 고르면 옵션을 기본값으로 되돌립니다."""
        self.menu, self.temp, self.shots, self.qty = menu, menu.temps[0], 0, 1

    def refresh(self):
        clear(self.content)
        temps = [button(t, lambda t=t: self.set(temp=t), checkable=True) for t in self.menu.temps]
        temps[self.menu.temps.index(self.temp)].setChecked(True)
        parts = [label(self.menu.emoji, "title", center=True), label(self.menu.name, "title", center=True),
                 label("온도"), row(*temps)]
        if self.menu.can_add_shot:
            parts.append(self.counter(f"샷 추가 (+{won(SHOT_PRICE)})", "shots", 0, 5))
        parts.append(self.counter("수량", "qty", 1, 20))
        for part in parts:
            self.content.addWidget(part)
        self.item = Item(self.menu, self.temp, self.shots)
        self.add_button.setText(f"{won(self.item.price * self.qty)} 담기")

    def counter(self, text, name, low, high):
        """'샷 추가 [-] 0 [+]' 한 줄. name 은 바꿀 변수의 이름("shots" 또는 "qty")입니다."""
        value = getattr(self, name)  # getattr(self, "qty") 는 self.qty 와 같습니다.
        # max/min 으로 low 보다 작아지거나 high 보다 커지지 않게 막습니다.
        return row(label(text), stepper(value, lambda: self.set(**{name: max(low, value - 1)}),
                                        lambda: self.set(**{name: min(high, value + 1)})))

    def set(self, **values):
        """옵션을 바꾸고 다시 그립니다. 예) self.set(qty=2) 는 self.qty = 2 와 같습니다."""
        vars(self).update(values)
        self.refresh()

    def add_to_cart(self):
        self.kiosk.cart.change(self.item, self.qty)
        self.kiosk.go("menu")


class Pay(Screen):
    def build(self):
        self.add(label("주문을 확인해 주세요", "title", center=True))
        self.notice = label(kind="notice")
        self.add(self.notice)
        self.order_list = self.add_list(QVBoxLayout, stretch=1)
        self.total = label(kind="title", center=True)
        self.add(self.total, label("※ 모의 결제입니다. 실제로 돈이 나가지 않습니다.", "small", center=True))
        methods = ["카드", "간편결제"]
        self.add(row(*[button(m, lambda m=m: self.kiosk.finish(m), "main") for m in methods]),
                 button("이전으로", lambda: self.kiosk.go("menu")))

    def refresh(self):
        clear(self.order_list)
        for item, qty in self.kiosk.cart.items.items():
            self.order_list.addWidget(label(f"{item.menu.name} ({item.options}) × {qty}    {won(item.price * qty)}"))
        self.notice.setText(f"[{self.kiosk.place}] {NOTICES[self.kiosk.place][0]}")
        self.total.setText(f"총 {won(self.kiosk.cart.total)}")


class Done(Screen):
    def build(self):
        self.number, self.notice = label(kind="number", center=True), label(kind="notice", center=True)
        self.box.addStretch()
        self.add(label("주문이 완료되었습니다", "title", center=True), label("주문번호", center=True),
                 self.number, self.notice)
        self.box.addStretch()
        self.add(label("잠시 후 처음 화면으로 돌아갑니다.", "small", center=True),
                 button("처음으로", self.kiosk.reset, "main"))

    def refresh(self):
        self.number.setText(str(self.kiosk.number))
        self.notice.setText(NOTICES[self.kiosk.place][1])
