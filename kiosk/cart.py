"""장바구니: 담기, 수량 바꾸기, 합계 계산. 화면 코드가 전혀 없어서 따로 테스트하기 쉽습니다."""
from dataclasses import dataclass

from menu import LARGE_PRICE, SHOT_PRICE, SYRUP_PRICE, Menu


@dataclass(frozen=True)
class Item:
    """옵션까지 고른 음료 한 종류. 예) 아메리카노 + ICE + 샷 1개"""
    menu: Menu
    temp: str
    shots: int = 0
    syrups: int = 0
    large: bool = False  # 큰 사이즈인지

    # @property 를 붙이면 item.price() 가 아니라 item.price 처럼 괄호 없이 쓸 수 있습니다.
    @property
    def price(self):
        # True 는 1, False 는 0 으로 계산되므로 큰 사이즈일 때만 LARGE_PRICE 가 더해집니다.
        return (self.menu.price + self.shots * SHOT_PRICE
                + self.syrups * SYRUP_PRICE + self.large * LARGE_PRICE)

    @property
    def options(self):
        """고른 옵션을 한 줄로. 예) HOT / 큰 사이즈 / 샷 1"""
        parts = [self.temp, "큰 사이즈" if self.large else "",
                 f"샷 {self.shots}" if self.shots else "", f"시럽 {self.syrups}" if self.syrups else ""]
        return " / ".join(part for part in parts if part)  # 빈 글자("")는 빼고 연결합니다.


class Cart:
    def __init__(self):
        # {음료: 수량} 모양의 딕셔너리. 예) {아메리카노 ICE: 2, 카페라떼 HOT: 1}
        # Item 이 frozen(수정 금지)이라서 딕셔너리의 키로 쓸 수 있습니다.
        self.items = {}

    def change(self, item, amount):
        """수량을 amount 만큼 바꿉니다. (담기: +1, 빼기: -1) 0개가 되면 목록에서 지웁니다."""
        # get(item, 0): 장바구니에 있으면 그 수량을, 없으면 0을 가져옵니다.
        self.items[item] = self.items.get(item, 0) + amount
        if self.items[item] <= 0:
            del self.items[item]

    def clear(self):
        self.items.clear()

    @property
    def count(self):
        return sum(self.items.values())

    @property
    def total(self):
        return sum(item.price * qty for item, qty in self.items.items())
