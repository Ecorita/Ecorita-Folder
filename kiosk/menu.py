"""메뉴판: 어떤 음료를 얼마에 파는지 적어 둔 파일. 메뉴를 바꾸고 싶으면 여기만 고치면 됩니다."""
from dataclasses import dataclass

SHOT_PRICE = 500  # 샷 1개 추가 가격. 바뀌지 않는 값(상수)은 대문자로 적는 것이 파이썬의 관례입니다.


# @dataclass 를 붙이면 __init__ 을 직접 쓰지 않아도 파이썬이 대신 만들어 줍니다.
# frozen=True 는 "한 번 만들면 수정 금지"라는 뜻입니다. (실수로 가격이 바뀌는 일을 막아 줍니다)
@dataclass(frozen=True)
class Menu:
    category: str
    name: str
    price: int
    emoji: str
    temps: tuple = ("ICE", "HOT")  # 고를 수 있는 온도. 값을 안 넣으면 이 기본값이 쓰입니다.
    can_add_shot: bool = False     # 샷 추가가 되는 메뉴인지


ICE = ("ICE",)  # 값이 1개인 튜플은 끝에 쉼표가 꼭 필요합니다. ("ICE")는 그냥 문자열입니다.

# ※ 가격은 모두 연습용 "예시 가격"이며 실제 매장 가격과 다릅니다.
MENUS = [
    Menu("커피", "아메리카노", 2000, "☕", can_add_shot=True),
    Menu("커피", "카페라떼", 3300, "☕", can_add_shot=True),
    Menu("커피", "바닐라라떼", 3800, "☕", can_add_shot=True),
    Menu("커피", "카라멜마키아토", 3900, "☕", can_add_shot=True),
    Menu("커피", "카페모카", 3900, "🍫", can_add_shot=True),
    Menu("커피", "콜드브루", 3500, "🧊", ICE, can_add_shot=True),
    Menu("라떼", "초코라떼", 3700, "🍫"),
    Menu("라떼", "녹차라떼", 3700, "🍵"),
    Menu("라떼", "고구마라떼", 3800, "🍠"),
    Menu("라떼", "딸기라떼", 4000, "🍓", ICE),
    Menu("라떼", "흑당버블라떼", 4200, "🧋", ICE),
    Menu("에이드", "레몬에이드", 3800, "🍋", ICE),
    Menu("에이드", "자몽에이드", 3800, "🍊", ICE),
    Menu("에이드", "청포도에이드", 3800, "🍇", ICE),
    Menu("에이드", "복숭아아이스티", 3000, "🍑", ICE),
    Menu("스무디", "딸기스무디", 4300, "🍓", ICE),
    Menu("스무디", "망고스무디", 4300, "🥭", ICE),
    Menu("스무디", "플레인요거트스무디", 4300, "🥛", ICE),
    Menu("티", "캐모마일", 2800, "🌼"),
    Menu("티", "페퍼민트", 2800, "🌿"),
]

# 메뉴에서 카테고리 이름만 뽑아 중복을 없앱니다. dict 의 키는 중복될 수 없고 순서가 유지됩니다.
CATEGORIES = list(dict.fromkeys(menu.category for menu in MENUS))
