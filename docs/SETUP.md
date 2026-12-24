# 설치와 사용 방법

프로젝트 소개는 [README](../README.md) 에 있습니다. 명령은 Windows PowerShell 기준입니다.

---

## 1. 설치

**① Python 3.12 설치**: [python.org](https://www.python.org/downloads/) 에서 3.12 버전을 받아 설치합니다.
설치 첫 화면에서 **"Add python.exe to PATH"** 를 꼭 체크하세요.
(최신 버전은 딥러닝 라이브러리 PyTorch 가 아직 지원하지 않을 수 있어 3.12 를 권장합니다.)

**② 프로젝트 폴더에서 가상환경 만들기**: 이 프로젝트 전용 파이썬 공간을 만듭니다.

```powershell
py -3.12 -m venv .venv
```

```powershell
.\.venv\Scripts\Activate.ps1
```

> "스크립트를 실행할 수 없습니다" 오류가 나면 한 번만 실행:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

**③ 그래픽카드(GPU)용 PyTorch 설치**: [pytorch.org](https://pytorch.org/get-started/locally/) 에서
Windows / Pip / Python / CUDA 를 선택하면 나오는 명령을 그대로 실행하세요. 예시:

```powershell
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126
```

**④ 나머지 라이브러리 설치**

```powershell
pip install -r requirements.txt
```

**⑤ GPU 인식 확인**: `True` 와 그래픽카드 이름이 나오면 성공입니다. GPU 가 없으면 CPU 로 동작합니다.

```powershell
python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

**⑥ 테스트 실행**: `OK` 가 나오면 핵심 로직이 정상입니다.

```powershell
python -m unittest -v
```

---

## 2. 5분 체험

이상 감지는 며칠 치 기록이 있어야 동작합니다. 그래서 **가짜 14일 데이터**(마지막 날 고양이가 아픈 상황)를
만들어 전체 흐름을 바로 볼 수 있게 했습니다.

```powershell
python -m catmon demo
```

출력 예시:
```
이상 감지 결과: 4건
🔔 ⚠️ 최근 2시간 활동량이 평소의 4% 수준으로 크게 줄었습니다. (현재 31 / 평소 762)
🔔 ⚠️ 'litter_box' 구역 방문이 평소보다 크게 늘었습니다. (최근 24시간 12회 / 평소 4.3회)
🔔 ⚠️ 'food_bowl' 구역 방문이 평소보다 크게 줄었습니다. (최근 24시간 1회 / 평소 5.8회)
[알림 제한] 오늘 최대 횟수 도달, 기록만 함: ... water_bowl ...
```
- 4번째 알림은 "하루 최대 3회" 제한 때문에 기록만 남았습니다 (알림 폭탄 방지).
- `data/reports/demo.png` 에 시간대별 활동량 그래프가 생깁니다.
- 건강한 경우 비교: `python -m catmon demo --healthy`

---

## 3. 텔레그램 알림 설정

1. 텔레그램에서 **@BotFather** 검색 → `/newbot` 입력 → 봇 이름 정하기
2. BotFather 가 알려주는 **토큰**(`123456:ABC...` 형태)을 복사
3. 프로젝트 폴더의 `.env.example` 을 복사해서 이름을 **`.env`** 로 바꾸고 토큰 입력:
   ```
   TELEGRAM_BOT_TOKEN=123456:ABC...
   ```
4. 텔레그램에서 **내가 만든 봇을 검색해 아무 메시지나 보내기** (예: "안녕")
5. 내 대화방 번호(chat_id) 찾기:
   ```powershell
   python -m catmon telegram-test
   ```
   출력된 숫자를 `.env` 의 `TELEGRAM_CHAT_ID=` 에 적습니다.
6. 다시 실행해서 테스트 메시지가 오면 완료:
   ```powershell
   python -m catmon telegram-test
   ```
7. 데모 알림을 실제로 받아보기:
   ```powershell
   python -m catmon demo --send
   ```

> ⚠️ `.env` 에는 비밀번호가 들어갑니다. 다른 사람에게 보내거나 GitHub 에 올리지 마세요
> (`.gitignore` 에 이미 등록되어 있습니다).

---

## 4. 내 고양이 영상으로 분석하기

**① 영상 촬영**: 휴대폰을 고정해 두고 찍은 영상을 `videos/` 폴더에 넣습니다 (`videos/README.txt` 참고).
- `videos/living_room.mp4`: 밥그릇·물그릇이 보이는 곳
- `videos/litter_room.mp4`: 화장실이 보이는 곳

**② 영상 시작 시각 적기**: `config.yaml` 의 `start_time` 에 촬영 시작 시각을 적으면 그래프 시간이 정확해집니다.
```yaml
    start_time: "2027-01-10 19:30:00"
```

**③ 영상과 고양이 인식 점검**: `data/check_카메라이름.jpg` 사진이 저장됩니다.
첫 실행 때는 YOLO 모델(`yolo11n.pt`, 약 6MB)이 자동으로 다운로드됩니다.

```powershell
python -m catmon check-camera --detect
```

**④ 구역 그리기**: 창이 열리면 밥그릇 주변을 마우스로 클릭해 둘러싸고 **Enter** → 다음 구역.

```powershell
python -m catmon zones --camera living_room --names food_bowl,water_bowl
```

```powershell
python -m catmon zones --camera litter_room --names litter_box
```

> 구역 이름은 `config.yaml` 의 `zone_rules` 와 같아야 규칙이 적용됩니다.
> 고양이 **발 위치**가 구역 안에 들어오면 방문으로 봅니다. 그릇보다 조금 넓게 그리세요.

**⑤ 분석 실행**: 분석 화면을 보면서 실행합니다 (`q` 로 종료).

```powershell
python -m catmon run --show
```

**⑥ 하루 요약 보고서**: 날짜를 바꿔 실행할 수 있고, `--send` 를 붙이면 텔레그램으로도 받습니다.

```powershell
python -m catmon report --date 2027-01-10
```

> 영상 몇 개만으로는 "평소" 를 학습할 수 없어 이상 감지 알림은 거의 오지 않습니다.
> 영상 분석 단계에서는 **탐지·활동량·방문 기록이 맞게 나오는지** 확인하는 것이 목표입니다.

---

## 5. 카메라 설치 후 실시간 분석

### 카메라 구매 체크리스트
| 항목 | 이유 |
|---|---|
| ✅ **RTSP 지원** (제품 설명에 "RTSP" 또는 "ONVIF") | 이 프로그램이 영상을 받아오는 방식입니다. **가장 중요** |
| ✅ 적외선 야간 촬영 | 고양이는 밤과 새벽에 활발합니다 |
| ✅ 1080p 이상, 와이파이(2.4GHz) | 보통 3~4만 원대 가정용 제품이면 충족 |
| ✅ 고정 설치 가능 (벽·선반) | 카메라가 움직이면 구역을 다시 그려야 합니다 |
| ⭕ 회전(PTZ) 기능 | 있어도 되지만, 분석할 때는 **한 방향으로 고정**해야 합니다 |

> **추천: TP-Link Tapo 유선(전원 어댑터) 모델**. 예: C210(회전형), C110(고정형)
> - Tapo 공식 안내에 따르면 **배터리 모델을 제외한 대부분**이 RTSP/ONVIF 를 지원합니다.
>   C410, C420, C425, D230 같은 배터리 모델은 지원하지 않으니 피하세요.
> - Tapo Care(유료 클라우드), SD 카드 녹화, RTSP 세 가지 중 **동시에 두 가지만** 쓸 수 있습니다.
>   이 프로그램을 쓰려면 Tapo Care 는 구독하지 마세요.
> - 다른 브랜드는 모델마다 다르니 **구매 전에 제품 설명에서 "RTSP" 지원을 꼭 확인**하세요.

### 설치 순서
1. 카메라 전용 앱으로 와이파이에 연결합니다. 데스크톱과 **같은 공유기**에 연결해야 합니다.
2. 앱 설정에서 **"카메라 계정"(RTSP 계정)** 을 만듭니다. 앱 로그인 계정과 다른 별도 아이디와 비밀번호입니다.
   (Tapo: 카메라 설정 → 고급 설정 → 카메라 계정)
3. 카메라의 **IP 주소**를 확인합니다 (앱의 기기 정보). 공유기 설정에서 **"고정 IP(DHCP 예약)"** 를 해두면 주소가 바뀌지 않습니다.
4. `.env` 에 적습니다:
   ```
   CAM1_IP=192.168.0.10
   CAM1_USER=카메라계정아이디
   CAM1_PASS=카메라계정비밀번호
   ```
5. `config.yaml` 의 영상 파일 `source` 줄을 지우고, 그 아래 RTSP `source` 줄의 `#` 을 지웁니다:
   ```yaml
   source: "rtsp://${CAM1_USER}:${CAM1_PASS}@${CAM1_IP}:554/stream1"
   ```
   > 주소 형식은 제조사마다 다릅니다. Tapo 는 `stream1`(고화질), `stream2`(저화질)입니다.
   > 다른 제품은 설명서에서 "RTSP URL" 을 찾아보세요.
6. 연결을 점검합니다.

   ```powershell
   python -m catmon check-camera --detect
   ```

7. 카메라 화면 기준으로 구역을 다시 그립니다 (4-④와 같은 명령).
8. 실행합니다. 이제 24시간 계속 돌아갑니다.

   ```powershell
   python -m catmon run
   ```

### 24시간 운영 팁
- Windows **설정 → 전원 → 절전 모드: 안 함** (PC 가 잠들면 분석이 멈춥니다)
- **처음 7일은 학습 기간**입니다. 이 기간에는 "6시간 동안 안 보임" 알림만 오고, 8일째부터 모든 규칙이 동작합니다.
- 카메라 연결이 10분 이상 끊기면 텔레그램으로 알려줍니다. 연결이 돌아오면 복구 알림도 옵니다.

---

## 6. 문제 해결

| 증상 | 해결 |
|---|---|
| `영상 파일이 없습니다` | `videos/` 의 파일 이름과 `config.yaml` 의 `source` 가 같은지 확인 |
| `check-camera` 에서 ❌ (RTSP) | ① PC 와 카메라가 같은 와이파이인지 ② 앱 계정이 아닌 **카메라 계정**인지 ③ IP 가 바뀌지 않았는지 ④ VLC 플레이어의 "네트워크 스트림 열기" 에 같은 주소를 넣어 재생되는지 확인 |
| 고양이를 못 찾음 | `conf_threshold` 를 0.25 정도로 낮추기. 카메라를 고양이가 크게 보이는 위치로 옮기기 |
| 밤에만 못 찾음 | `data/samples/` 의 밤 사진을 라벨링해 추가 학습하고, 결과 모델 경로를 `detection.model` 에 넣기 |
| 방문 횟수가 너무 많음 | 구역을 조금 넓게 다시 그리거나 `exit_seconds` 를 10 정도로 늘리기 |
| GPU 를 안 씀 | 1-⑤ 확인. `False` 면 PyTorch 를 CUDA 버전으로 다시 설치 |
| 텔레그램이 안 옴 | `python -m catmon telegram-test` 실행. 봇에게 먼저 메시지를 보냈는지 확인 |
