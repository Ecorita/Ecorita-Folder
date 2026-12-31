"""키오스크 실행 파일.

실행:  python main.py        (창 크기 540x960)
       python main.py 2      (2배 크기, 1080x1920 키오스크 화면용)
"""
import os
import sys
from pathlib import Path

from PySide6.QtCore import QEvent, QTimer
from PySide6.QtWidgets import QApplication, QStackedWidget

import screens
from cart import Cart
from payment import Payment
from printer import print_out
from storage import save_order
from style import STYLE
from widgets import Popup

DATA_DIR = Path(__file__).parent / "data"  # 주문 기록과 출력물을 저장하는 폴더
IDLE_SECONDS = 60  # 이 시간 동안 터치가 없으면 처음 화면으로 돌아갑니다.
DONE_SECONDS = 7   # 대기번호를 보여 주는 시간


class Kiosk(QStackedWidget):
    """화면 여러 장을 카드처럼 겹쳐 놓고 한 장만 보여 주는 창. 주문 상태도 여기서 관리합니다."""

    def __init__(self, data=DATA_DIR):
        super().__init__()
        self.setWindowTitle("CAFE PY 키오스크 (학습용)")
        # 저장 폴더를 바깥에서 받으면, 테스트할 때 임시 폴더로 바꿀 수 있습니다.
        self.db, self.print_dir = data / "orders.db", data / "prints"
        self.cart, self.place, self.payment = Cart(), "매장", Payment(0)
        self.number, self.paper = 0, ""  # 대기번호, 출력물 내용
        self.name, self.history = "start", []  # 지금 화면, 지나온 화면들
        self.timer = QTimer(self, singleShot=True)  # 시간이 다 되면 한 번만 울리는 알람
        self.timer.timeout.connect(self.time_over)

        self.pages = {
            "start": screens.Start(self), "place": screens.Place(self), "menu": screens.MenuBoard(self),
            "option": screens.Option(self), "pay": screens.Pay(self), "point": screens.Point(self),
            "method": screens.Method(self), "voucher": screens.Voucher(self),
            "receipt": screens.Receipt(self), "done": screens.Done(self),
        }
        for page in self.pages.values():
            self.addWidget(page)
        self.popup = Popup(self)
        self.reset()

    # ---------------- 화면 이동

    def show_page(self, name, seconds=IDLE_SECONDS):
        """name 화면을 보여 주고 알람을 다시 맞춥니다."""
        self.name = name
        self.pages[name].refresh()
        self.setCurrentWidget(self.pages[name])
        self.timer.start(seconds * 1000)  # 단위가 밀리초(1/1000초)라서 1000을 곱합니다.

    def go(self, name, seconds=IDLE_SECONDS):
        """앞으로 이동하면서 지나온 화면을 history 에 적어 둡니다."""
        if name in self.history:  # 이미 지나온 화면이면 그 뒤의 기록을 지웁니다. (메뉴 → 옵션 → 메뉴)
            del self.history[self.history.index(name):]
        else:
            self.history.append(self.name)
        self.show_page(name, seconds)

    def back(self):
        """이전 버튼: 마지막에 적어 둔 화면으로 돌아갑니다. 시작 화면으로 갈 때는 홈 버튼과 같습니다."""
        if self.history[-1] == "start":
            self.home()
        else:
            self.show_page(self.history.pop())  # pop: 마지막 값을 꺼내면서 목록에서 지웁니다.

    def home(self):
        """홈 버튼: 담은 메뉴가 있으면 정말 지울지 한 번 더 물어봅니다."""
        if self.cart.count:
            self.popup.open("처음 화면으로 갈까요?", "담은 메뉴가 모두 삭제됩니다.",
                            ("계속 주문하기", None, "main"), ("처음으로", self.reset, ""))
        else:
            self.reset()

    def reset(self):
        """다음 손님을 위해 전부 비우고 처음 화면으로 갑니다."""
        self.popup.hide()
        self.cart.clear()
        self.payment = Payment(0)
        self.history.clear()
        self.pages["menu"].start_new()
        self.show_page("start")

    def time_over(self):
        """알람이 울렸을 때. 영수증을 고르지 않고 떠난 손님의 주문서는 출력해 둡니다."""
        if self.name == "receipt":
            self.print_papers(False)
        else:
            self.reset()

    # ---------------- 주문과 결제

    def choose_menu(self, menu):
        self.pages["option"].open(menu)
        self.go("option")

    def finish(self):
        """결제 성공: 주문 저장, 상품권 차감, 포인트 적립을 한 번에 확정합니다."""
        self.number = save_order(self.cart, self.place, self.payment, self.db)
        self.go("receipt")

    def print_papers(self, with_receipt):
        """주문서(와 영수증)를 출력하고 대기번호 화면으로 갑니다."""
        self.paper = print_out(self.number, self.place, self.cart, self.payment, with_receipt, self.print_dir)
        self.go("done", DONE_SECONDS)

    # ---------------- Qt 가 자동으로 불러 주는 함수 (이름을 바꾸면 안 됩니다)

    def resizeEvent(self, event):
        """창 크기가 바뀌면 팝업도 같은 크기로 맞춥니다."""
        super().resizeEvent(event)
        self.popup.setGeometry(self.rect())

    def eventFilter(self, target, event):
        """앱의 모든 이벤트가 여기를 거칩니다. 화면을 누르면 알람 시간을 처음부터 다시 잽니다."""
        if event.type() == QEvent.MouseButtonPress:
            self.timer.start()
        return False  # False: 이벤트를 막지 않고 원래 가던 곳으로 보냅니다.


def main():
    if len(sys.argv) > 1:  # "python main.py 2" 처럼 숫자를 붙였다면 그만큼 확대합니다.
        os.environ["QT_SCALE_FACTOR"] = sys.argv[1]
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    kiosk = Kiosk()
    app.installEventFilter(kiosk)
    # 노트북처럼 화면이 낮으면 창 높이를 화면에 맞춰 줄입니다. (40은 제목 표시줄 자리)
    screen_height = app.primaryScreen().availableGeometry().height()
    kiosk.resize(540, min(960, screen_height - 40))
    kiosk.show()
    sys.exit(app.exec())  # 창을 닫을 때까지 계속 실행됩니다.


if __name__ == "__main__":
    main()
