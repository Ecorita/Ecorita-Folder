# ☕ 카페 키오스크 (학습용)

더벤티 스타일의 세로형 키오스크를 파이썬으로 만든 연습 프로젝트입니다. 더벤티와 관계없는 비공식 프로젝트이며, 가격은 예시이고 결제는 모의 결제입니다.

![키오스크 화면](docs/screens.png)

## 실행

파이썬 3.10 이상이 필요합니다.

```bash
cd kiosk
python -m pip install -r requirements.txt   # 처음 한 번만
python main.py                              # 키오스크 실행 (python main.py 2 는 2배 크기)
python storage.py                           # 저장된 주문 보기
python -m unittest -v                       # 자동 테스트
```

## 화면 흐름

```mermaid
flowchart LR
    A[시작] --> B[매장 / 포장] --> C[메뉴 + 장바구니]
    C --> D[옵션] --> C
    C --> E[결제] --> F[주문번호] --> A
```

60초 동안 터치가 없으면 장바구니를 비우고 시작 화면으로 돌아갑니다.

## 공부 순서

쉬운 파일부터 이 순서로 읽는 것을 추천합니다.

| 순서 | 파일 | 하는 일 | 배우는 것 |
|---|---|---|---|
| 1 | `menu.py` | 메뉴와 가격 | dataclass, 리스트, 튜플 |
| 2 | `cart.py` | 장바구니 계산 | 클래스, 딕셔너리, property |
| 3 | `test_kiosk.py` | 계산 확인 | unittest |
| 4 | `storage.py` | 주문 저장 | SQLite, with 문 |
| 5 | `widgets.py` | 버튼, 글자 부품 | 함수 재사용, lambda |
| 6 | `screens.py` | 화면 6개 | 상속, 반복문으로 화면 만들기 |
| 7 | `main.py` | 화면 이동, 실행 | 타이머, 이벤트 |

`style.py`는 색과 글자 크기를 바꾸고 싶을 때 보면 됩니다.

## 연습 문제

1. `menu.py`에 새 메뉴를 하나 추가해 보세요.
2. `style.py`에서 보라색(`#5b2a86`)을 다른 색으로 바꿔 보세요.
3. `cart.py`의 `Item`에 "시럽 추가" 옵션을 넣어 보세요. (힌트: `shots`가 쓰인 곳을 모두 찾아보세요)
