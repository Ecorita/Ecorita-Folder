"""키오스크 실행 파일.

실행:  python main.py        (창 크기 540x960)
       python main.py 2      (2배 크기, 1080x1920 키오스크 화면용)
"""
import os
import sys

from PySide6.QtCore import QEvent, QTimer
from PySide6.QtWidgets import QApplication, QStackedWidget

import screens
from cart import Cart
from storage import save_order
from style import STYLE

IDLE_SECONDS = 60  # 이 시간 동안 터치가 없으면 처음 화면으로 돌아갑니다.
DONE_SECONDS = 7   # 주문번호를 보여 주는 시간


class Kiosk(QStackedWidget):
    """화면 여러 장을 카드처럼 겹쳐 놓고 한 장만 보여 주는 창. 주문 상태도 여기서 관리합니다."""

    def __init__(self, save=save_order):
        super().__init__()
        self.setWindowTitle("더벤티 키오스크 (학습용)")
        self.save = save  # 저장 함수를 바깥에서 받으면, 테스트할 때 가짜 함수로 바꿀 수 있습니다.
        self.cart, self.place, self.number = Cart(), "매장", 0
        self.timer = QTimer(self, singleShot=True)  # 시간이 다 되면 한 번만 울리는 알람
        self.timer.timeout.connect(self.reset)

        self.pages = {
            "start": screens.Start(self), "place": screens.Place(self), "menu": screens.MenuBoard(self),
            "option": screens.Option(self), "pay": screens.Pay(self), "done": screens.Done(self),
        }
        for page in self.pages.values():
            self.addWidget(page)
        self.reset()

    def go(self, name, seconds=IDLE_SECONDS):
        """name 화면으로 이동하고 알람을 다시 맞춥니다."""
        self.pages[name].refresh()
        self.setCurrentWidget(self.pages[name])
        self.timer.start(seconds * 1000)  # 단위가 밀리초(1/1000초)라서 1000을 곱합니다.

    def reset(self):
        """다음 손님을 위해 전부 비우고 처음 화면으로 갑니다."""
        self.cart.clear()
        self.pages["menu"].start_new()
        self.go("start")

    def choose_menu(self, menu):
        self.pages["option"].open(menu)
        self.go("option")

    def finish(self, method):
        """모의 결제: 주문을 저장하고 주문번호 화면으로 갑니다. 실제 결제를 붙인다면 이 자리입니다."""
        self.number = self.save(self.cart, self.place, method)
        self.go("done", DONE_SECONDS)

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
