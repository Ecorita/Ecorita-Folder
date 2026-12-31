"""결제 계산: 상품권, 남은 금액, 적립 포인트. 화면 코드가 없어서 따로 테스트하기 쉽습니다."""
from dataclasses import dataclass

POINT_PERCENT = 5  # 카드·간편결제 금액의 5%를 적립합니다.


def split_payment(total, voucher_balance=0):
    """상품권을 먼저 쓰고, (상품권 사용액, 남은 금액, 적립 포인트)를 돌려줍니다."""
    voucher_used = min(total, voucher_balance)  # 둘 중 작은 금액까지만 쓸 수 있습니다.
    remain = total - voucher_used
    point = remain * POINT_PERCENT // 100       # // 는 나눈 뒤 소수점 아래를 버립니다.
    return voucher_used, remain, point


@dataclass
class Payment:
    """손님 한 명의 결제 정보. 결제가 성공하기 전에는 여기에만 적어 두고, 저장(DB)은 바꾸지 않습니다."""
    total: int
    phone: str = ""         # 비어 있으면 적립하지 않습니다.
    voucher: str = ""       # 상품권 번호. 비어 있으면 상품권을 쓰지 않습니다.
    voucher_balance: int = 0
    method: str = ""        # 카드결제 또는 간편결제

    @property
    def voucher_used(self):
        return split_payment(self.total, self.voucher_balance)[0]

    @property
    def remain(self):
        return split_payment(self.total, self.voucher_balance)[1]

    @property
    def point(self):
        return split_payment(self.total, self.voucher_balance)[2] if self.phone else 0

    @property
    def summary(self):
        """주문 내역에 남길 결제 방법. 예) 모바일상품권 + 카드결제"""
        used = ["모바일상품권"] if self.voucher_used else []
        return " + ".join(used + ([self.method] if self.remain else []))


def approve(amount, fail=False):
    """모의 승인: 성공하면 True. 실제 카드 단말기를 붙인다면 이 함수만 바꾸면 됩니다."""
    return amount > 0 and not fail


def is_demo_phone(digits):
    """개인정보를 지키려고 가상 번호(010-0000-0000 ~ 010-0000-9999)만 받습니다."""
    return len(digits) == 11 and digits.startswith("0100000")


def hyphen(digits, first):
    """숫자 사이에 - 를 넣습니다. first 는 첫 묶음의 길이. 예) 01000001234 -> 010-0000-1234"""
    groups = [digits[:first], digits[first:first + 4], digits[first + 4:]]
    return "-".join(group for group in groups if group)
