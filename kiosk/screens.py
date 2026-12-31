"""손님이 보는 화면 10개. 화면 하나가 클래스 하나입니다.

주문:  Start(시작) → Place(매장/포장) → MenuBoard(메뉴+장바구니) ⇄ Option(옵션) → Pay(주문 확인)
결제:  Point(포인트 적립) → Method(결제 방법) ⇄ Voucher(모바일상품권)
완료:  Receipt(영수증 선택) → Done(대기번호)

모든 화면은 kiosk 를 받아 둡니다. kiosk 는 main.py 의 Kiosk 로, 화면 이동과 장바구니를 맡고 있습니다.
refresh() 는 화면이 나타날 때마다 Kiosk 가 불러 줍니다. 최신 내용으로 다시 그리는 곳입니다.
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QCheckBox, QGridLayout, QLabel, QScrollArea, QSizePolicy, QVBoxLayout,
                               QWidget)

from cart import Item
from menu import CATEGORIES, IMAGE_DIR, LARGE_PRICE, MENUS, SHOT_PRICE, SYRUP_PRICE
from payment import Payment, approve, hyphen, is_demo_phone, split_payment
from storage import voucher_balance
from widgets import (button, clear, header, image_button, keypad, label, menu_card, picture, row, sharp,
                     stepper, won)

# 매장과 포장은 안내 문구가 다르므로 두 가지를 모두 준비합니다. {장소: (주문할 때, 주문 후)}
NOTICES = {
    "매장": ("매장에서는 다회용 컵에 담아 드립니다.", "주문하신 메뉴를 정성껏 준비 중입니다.\n번호가 불리면 픽업대에서 받아 주세요.\n다 드신 컵은 반납해 주세요."),
    "포장": ("포장은 일회용 컵에 담아 드립니다.", "주문하신 메뉴를 정성껏 준비 중입니다.\n번호가 불리면 픽업대에서 받아 주세요.\n캐리어가 필요하면 직원에게 말씀해 주세요."),
}


class Screen(QWidget):
    """모든 화면의 공통 부모. 아래 화면들은 이 클래스를 상속받아 겹치는 코드를 줄입니다."""

    nav = True  # 위쪽에 [이전]과 [홈] 버튼을 보여 줄지. 필요 없는 화면은 False 로 바꿉니다.

    def __init__(self, kiosk):
        super().__init__()
        self.setObjectName("page")
        self.setAttribute(Qt.WA_StyledBackground)  # style.py 의 배경색이 칠해지게 합니다.
        self.kiosk = kiosk
        self.outer = QVBoxLayout(self)  # 위젯을 위에서 아래로 쌓는 상자
        self.outer.setContentsMargins(0, 0, 0, 0)
        self.outer.addWidget(header(kiosk.back, kiosk.home) if self.nav else header())
        self.box = QVBoxLayout()        # 머리글 아래의 내용이 들어갈 상자
        self.box.setContentsMargins(12, 6, 12, 12)
        self.outer.addLayout(self.box, 1)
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


# ---------------------------------------------------------------- 시작

class Start(Screen):
    def build(self):
        self.outer.itemAt(0).widget().hide()  # 시작 화면은 전체가 버튼이라 머리글을 숨깁니다.
        self.box.setContentsMargins(0, 0, 0, 0)
        logo = QLabel(alignment=Qt.AlignCenter)
        logo.setPixmap(sharp(QPixmap(str(IMAGE_DIR / "logo.png")), 300))
        start = image_button(lambda: self.kiosk.go("place"), "start",
                             logo, label("어서 오세요", "welcome", center=True),
                             label("주문을 도와드리겠습니다.", center=True),
                             label("화면을 터치해 주세요", "touch", center=True))
        layout = start.layout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setAlignment(Qt.Alignment())  # 가운데로 모으지 않고 화면 전체를 씁니다.
        layout.insertStretch(0)              # 로고 위의 빈 공간
        layout.insertStretch(4)              # 안내 띠를 맨 아래로 밀어 주는 빈 공간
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

    def choose(self, place):
        self.kiosk.place = place
        self.kiosk.go("menu")


# ---------------------------------------------------------------- 주문

class MenuBoard(Screen):
    """위: 카테고리 / 가운데: 메뉴 / 아래: 장바구니"""

    def build(self):
        # 카테고리마다 버튼을 하나씩 만듭니다. [ ... for ... ] 는 반복문으로 리스트를 만드는 짧은 문법입니다.
        self.tabs = [button(c, lambda c=c: self.show_category(c), checkable=True) for c in CATEGORIES]
        self.add(row(*self.tabs))  # * 는 리스트를 풀어서 하나씩 넘깁니다.
        self.grid = self.add_list(QGridLayout, stretch=2)  # 메뉴 2 : 장바구니 1 비율
        self.add(label("※ 표시된 가격은 연습용 예시 가격입니다.", "small"))
        self.summary = label()
        self.add(row(self.summary, button("전체 삭제", self.clear_cart)))
        self.cart_list = self.add_list(QVBoxLayout, stretch=1)
        self.pay = button("", lambda: self.kiosk.go("pay"), "main")
        self.add(self.pay)

    def show_category(self, category):
        clear(self.grid)
        menus = [menu for menu in MENUS if menu.category == category]
        for i, menu in enumerate(menus):  # enumerate: 번호(0, 1, 2...)와 값을 함께 꺼냅니다.
            card = menu_card(menu, lambda menu=menu: self.kiosk.choose_menu(menu))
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
        self.pay.setText(f"{won(cart.total)} 주문하기" if cart.count else "메뉴를 담아 주세요")
        self.pay.setEnabled(cart.count > 0)  # 장바구니가 비어 있으면 주문 버튼을 잠급니다.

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
        self.content.setSpacing(12)
        self.add_button = button("", self.add_to_cart, "main")
        self.add(self.add_button, button("선택 취소", lambda: self.kiosk.go("menu")))

    def open(self, menu):
        """새 메뉴를 고르면 옵션을 기본값으로 되돌립니다."""
        self.menu, self.temp, self.large = menu, menu.temps[0], False
        self.shots, self.syrups, self.qty = 0, 0, 1

    def refresh(self):
        clear(self.content)
        photo = QLabel(alignment=Qt.AlignCenter)
        photo.setPixmap(sharp(picture(self.menu), 150))
        parts = [photo, label(self.menu.name, "title", center=True),
                 label("온도"), self.choices("temp", {temp: temp for temp in self.menu.temps}),
                 label("사이즈"), self.choices("large", {"기본": False, f"큰 사이즈 (+{won(LARGE_PRICE)})": True})]
        if self.menu.can_add_shot:
            parts.append(self.counter(f"샷 추가 (+{won(SHOT_PRICE)})", "shots", 0, 5))
        parts += [self.counter(f"시럽 추가 (+{won(SYRUP_PRICE)})", "syrups", 0, 5),
                  self.counter("수량", "qty", 1, 20)]
        for part in parts:
            self.content.addWidget(part)
        self.item = Item(self.menu, self.temp, self.shots, self.syrups, self.large)
        self.add_button.setText(f"{won(self.item.price * self.qty)} 담기")

    def choices(self, name, values):
        """여러 개 중 하나를 고르는 버튼 줄. values 는 {버튼 글자: 저장할 값} 입니다."""
        buttons = [button(text, lambda value=value: self.set(**{name: value}), checkable=True)
                   for text, value in values.items()]
        # 지금 고른 값이 몇 번째인지 찾아서 그 버튼을 눌린 상태로 만듭니다.
        buttons[list(values.values()).index(getattr(self, name))].setChecked(True)
        return row(*buttons)

    def counter(self, text, name, low, high):
        """'샷 추가 [-] 0 [+]' 한 줄. name 은 바꿀 변수의 이름("shots", "syrups", "qty")입니다."""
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
    """주문 확인"""

    def build(self):
        self.add(label("주문을 확인해 주세요", "title", center=True))
        self.notice = label(kind="notice")
        self.add(self.notice)
        self.order_list = self.add_list(QVBoxLayout, stretch=1)
        self.total = label(kind="title", center=True)
        self.add(self.total, label("※ 모의 결제입니다. 실제로 돈이 나가지 않습니다.", "small", center=True),
                 button("결제하기", self.start_payment, "main"),
                 button("메뉴 더 담기", lambda: self.kiosk.go("menu")))

    def refresh(self):
        clear(self.order_list)
        for item, qty in self.kiosk.cart.items.items():
            self.order_list.addWidget(label(f"{item.menu.name} ({item.options}) × {qty}    {won(item.price * qty)}"))
        self.notice.setText(f"[{self.kiosk.place}] {NOTICES[self.kiosk.place][0]}")
        self.total.setText(f"총 {won(self.kiosk.cart.total)}")

    def start_payment(self):
        self.kiosk.payment = Payment(self.kiosk.cart.total)  # 새 결제를 시작합니다.
        self.kiosk.go("point")


# ---------------------------------------------------------------- 결제

class NumberScreen(Screen):
    """숫자판으로 번호를 입력하는 화면의 공통 부모. Point 와 Voucher 가 상속받습니다."""

    length = 11  # 번호 전체 자릿수
    first = 3    # 하이픈(-) 앞 첫 묶음의 자릿수

    def make_input(self):
        """번호 표시줄, 숫자판, 확인 버튼을 준비합니다."""
        self.display = label(kind="input", center=True)
        self.pad, self.confirm_button = keypad(self.press, self.confirm)

    def press(self, key):
        if key == "지움":
            self.digits = self.digits[:-1]  # 마지막 글자만 뺀 나머지
        elif len(self.digits) < self.length:
            self.digits += key
        self.draw()

    def draw(self):
        """입력한 번호에 맞게 화면을 고칩니다."""
        self.display.setText(hyphen(self.digits, self.first) or " ")


class Point(NumberScreen):
    def build(self):
        self.make_input()
        self.error = label(kind="error", center=True)
        self.add(label("포인트를 적립하시겠어요?", "title", center=True), self.display, self.error,
                 label("카드·간편결제 금액의 5%가 적립됩니다.\n"
                       "연습용이므로 가상 번호(010-0000-0000 ~ 9999)만 쓸 수 있습니다.", "small", center=True), self.pad)
        self.box.addStretch()
        self.add(button("적립하지 않고 결제하기", lambda: self.kiosk.go("method")))

    def refresh(self):
        self.kiosk.payment.phone = ""
        self.digits = "0100000"  # 가상 번호의 앞자리는 미리 넣어 둡니다.
        self.draw()

    def draw(self):
        super().draw()  # 부모(NumberScreen)의 draw 를 먼저 실행합니다.
        good = is_demo_phone(self.digits)
        self.confirm_button.setEnabled(good)
        # 11자리를 다 넣었는데 틀렸거나, 앞자리를 지웠을 때만 안내합니다.
        wrong = not good and (len(self.digits) == self.length or len(self.digits) < 7)
        self.error.setText("번호를 다시 확인해 주세요." if wrong else " ")

    def confirm(self):
        self.kiosk.payment.phone = self.digits
        self.kiosk.go("method")


class Method(Screen):
    def build(self):
        self.square_list = []  # 정사각형 버튼들. 화면 크기에 맞춰 한꺼번에 크기를 바꿀 때 씁니다.
        self.amount = label(kind="title", center=True)
        self.used = label(kind="notice", center=True)
        self.add(label("결제 방법을 선택해 주세요", "title", center=True), self.amount, self.used,
                 self.squares(("💳", "카드결제", "카드를 넣거나 대 주세요", lambda: self.pay("카드결제")),
                              ("📱", "간편결제", "휴대전화를 대 주세요", lambda: self.pay("간편결제"))),
                 self.squares(("🎁", "모바일상품권", "상품권 번호를 입력해 주세요", lambda: self.kiosk.go("voucher"))),
                 label("모의 결제입니다. 실제로 돈이 나가지 않습니다.", "small", center=True))
        self.box.addStretch()
        # 진짜 카드 단말기가 없으므로, 결제 실패는 이 칸을 체크해서 연습합니다.
        self.fail = QCheckBox("연습용: 이번 결제를 일부러 실패시키기")
        self.add(self.fail, button("결제 취소", lambda: self.kiosk.go("menu")))

    def refresh(self):
        payment = self.kiosk.payment
        self.fail.setChecked(False)
        self.amount.setText(f"결제할 금액 {won(payment.remain)}")
        self.used.setText(f"모바일상품권 {won(payment.voucher_used)} 사용 예정")
        self.used.setVisible(payment.voucher_used > 0)

    def squares(self, *items):
        """(그림, 이름, 설명, 눌렀을 때 할 일) 묶음을 받아 정사각형 버튼을 한 줄에 나란히 놓습니다."""
        buttons = [image_button(action, "square", label(icon, "icon", center=True),
                                label(name, "name", center=True), label(text, "small", center=True))
                   for icon, name, text, action in items]
        self.square_list += buttons
        line = row(*buttons)
        line.layout().insertStretch(0)  # 양쪽 끝에 빈 공간을 넣어 버튼을 가운데로 모읍니다.
        line.layout().addStretch()
        return line

    def resizeEvent(self, event):
        """창 크기가 정해지면 Qt 가 불러 줍니다. 창이 낮으면 정사각형도 작게 만들어 화면에 다 들어가게 합니다."""
        super().resizeEvent(event)
        side = max(125, min(250, (self.height() - 380) // 2))  # 380: 나머지 글과 버튼의 높이
        for square in self.square_list:
            square.setFixedSize(side, side)
            square.findChildren(QLabel)[-1].setVisible(side >= 180)  # 버튼이 작으면 설명 글은 숨깁니다.

    def pay(self, method):
        payment = self.kiosk.payment
        payment.method = method
        if approve(payment.remain, self.fail.isChecked()):
            self.kiosk.finish()
        else:  # 아직 저장 전이라서 상품권, 포인트, 장바구니는 하나도 바뀌지 않았습니다.
            self.kiosk.popup.open("결제하지 못했습니다", "결제 수단을 확인한 뒤 다시 시도해 주세요.\n담은 메뉴는 그대로 남아 있습니다.",
                                  ("다시 시도", lambda: self.retry(method), "main"),
                                  ("결제 취소", lambda: self.kiosk.go("menu"), ""))

    def retry(self, method):
        self.fail.setChecked(False)
        self.pay(method)


class Voucher(NumberScreen):
    length, first = 12, 4

    def build(self):
        self.make_input()
        self.amounts = label(kind="notice")
        self.pay_button = button("", self.use, "main")
        self.add(label("모바일상품권 번호 입력", "title", center=True), self.display, self.amounts, self.pad,
                 label("연습용 0000-0000-0001 (1만원) / 0000-0000-0002 (2만원)", "small", center=True))
        self.box.addStretch()
        self.add(self.pay_button)

    def refresh(self):
        self.kiosk.payment.voucher, self.kiosk.payment.voucher_balance = "", 0
        self.digits, self.balance = "", 0
        self.draw()

    def press(self, key):
        self.balance = 0  # 번호를 고치면 확인을 다시 받아야 합니다.
        super().press(key)

    def draw(self):
        super().draw()
        total = self.kiosk.payment.total
        used, remain, _ = split_payment(total, self.balance)
        self.amounts.setText(f"주문 금액  {won(total)}\n상품권 사용  −{won(used)}\n남은 금액  {won(remain)}")
        self.confirm_button.setEnabled(len(self.digits) == self.length)
        self.pay_button.setEnabled(self.balance > 0)
        self.pay_button.setText("번호를 입력하고 확인을 눌러 주세요" if not self.balance
                                else f"남은 {won(remain)} 결제하기" if remain else "상품권으로 결제하기")

    def confirm(self):
        balance = voucher_balance(self.digits, self.kiosk.db)
        if balance:
            self.balance = balance
            self.draw()
        else:  # None 이면 없는 번호, 0 이면 다 쓴 상품권입니다.
            text = "사용할 수 없는 번호입니다." if balance is None else "이미 모두 사용한 상품권입니다."
            self.kiosk.popup.open("상품권 확인", text, ("확인", lambda: self.kiosk.go("method"), "main"))

    def use(self):
        payment = self.kiosk.payment
        payment.voucher, payment.voucher_balance = self.digits, self.balance
        if payment.remain:
            self.kiosk.go("method")
        else:  # 상품권만으로 충분하면 카드 결제를 건너뜁니다.
            self.kiosk.finish()


# ---------------------------------------------------------------- 완료

class Receipt(Screen):
    nav = False  # 이미 결제가 끝났으므로 이전으로 돌아갈 수 없습니다.

    def build(self):
        self.box.addStretch()
        self.add(label("결제가 완료되었습니다", "title", center=True), label("영수증을 출력할까요?", center=True),
                 button("영수증 받기\n영수증과 주문서를 함께 출력합니다.", lambda: self.kiosk.print_papers(True), "method"),
                 button("주문서만 받기\n대기번호가 적힌 주문서만 출력합니다.", lambda: self.kiosk.print_papers(False), "method"))
        self.box.addStretch()


class Done(Screen):
    nav = False

    def build(self):
        self.number, self.notice = label(kind="number", center=True), label(kind="notice", center=True)
        self.point = label(center=True)
        self.add(label("주문이 완료되었습니다", "title", center=True), label("대기번호", center=True),
                 self.number, self.notice, self.point)
        self.paper = QLabel()  # 출력물 미리보기. 칸을 맞춰야 해서 자동 줄바꿈을 쓰지 않습니다.
        self.paper.setProperty("kind", "paper")
        preview = self.add_list(QVBoxLayout, stretch=1)
        preview.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        preview.addWidget(self.paper)
        self.add(label("잠시 후 처음 화면으로 돌아갑니다.", "small", center=True),
                 button("처음으로", self.kiosk.reset, "main"))

    def refresh(self):
        payment = self.kiosk.payment
        self.number.setText(str(self.kiosk.number))
        self.notice.setText(NOTICES[self.kiosk.place][1])
        self.point.setText(f"{payment.point:,}포인트가 적립되었습니다.")
        self.point.setVisible(payment.point > 0)
        self.paper.setText(self.kiosk.paper)
