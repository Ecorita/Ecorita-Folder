"""장바구니: 담기, 수량 바꾸기, 합계 계산. 화면 코드가 전혀 없어서 따로 테스트하기 쉽습니다."""
from dataclasses import dataclass

from menu import SHOT_PRICE, Menu


@dataclass(frozen=True)
class Item:
    """옵션까지 고른 음료 한 종류. 예) 아메리카노 + ICE + 샷 1개"""
    menu: Menu
    temp: str
    shots: int = 0

    # @property 를 붙이면 item.price() 가 아니라 item.price 처럼 괄호 없이 쓸 수 있습니다.
    @property
    def price(self):
        return self.menu.price + self.shots * SHOT_PRICE

    @property
    def options(self):
        return self.temp + (f" / 샷 {self.shots}개 추가" if self.shots else "")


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
