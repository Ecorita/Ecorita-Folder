"""알림 모듈: 텔레그램 전송 + 알림 폭탄 방지(하루 최대 횟수, 같은 알림 쿨다운).

텔레그램 설정이 없으면 화면(콘솔)에만 출력합니다.
"""
from __future__ import annotations

from datetime import datetime
from typing import Callable

from .anomaly import Finding
from .storage import Storage

API = "https://api.telegram.org/bot{token}/{method}"


class TelegramNotifier:
    def __init__(self, token: str, chat_id: str, enabled: bool = True, timeout: float = 15):
        self.token = (token or "").strip()
        self.chat_id = str(chat_id or "").strip()
        self.enabled = enabled and bool(self.token and self.chat_id)
        self.timeout = timeout

    def _post(self, method: str, data: dict, files: dict | None = None) -> bool:
        import requests

        try:
            r = requests.post(API.format(token=self.token, method=method), data=data,
                              files=files, timeout=self.timeout)
            if not r.ok:
                print(f"[텔레그램] 전송 실패 {r.status_code}: {r.text[:200]}")
            return r.ok
        except requests.RequestException as e:
            print(f"[텔레그램] 연결 오류: {e}")
            return False

    def send_message(self, text: str) -> bool:
        return self._post("sendMessage", {"chat_id": self.chat_id, "text": text})

    def send_photo(self, jpeg: bytes, caption: str) -> bool:
        return self._post("sendPhoto", {"chat_id": self.chat_id, "caption": caption[:1000]},
                          files={"photo": ("snapshot.jpg", jpeg, "image/jpeg")})

    @staticmethod
    def find_chat_ids(token: str) -> list[tuple[str, str]]:
        """봇에게 메시지를 보낸 대화방의 (chat_id, 이름) 목록. chat_id 를 모를 때 사용."""
        import requests

        r = requests.get(API.format(token=token.strip(), method="getUpdates"), timeout=15)
        r.raise_for_status()
        found = {}
        for upd in r.json().get("result", []):
            chat = (upd.get("message") or upd.get("channel_post") or {}).get("chat")
            if chat:
                found[str(chat["id"])] = chat.get("first_name") or chat.get("title") or ""
        return list(found.items())


def _local_midnight(ts: float) -> float:
    d = datetime.fromtimestamp(ts)
    return d.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


class AlertManager:
    def __init__(self, storage: Storage, notifier: TelegramNotifier, cfg_alerts: dict,
                 snapshot_provider: Callable[[], bytes | None] | None = None,
                 on_alert: Callable[[float], None] | None = None):
        self.db = storage
        self.notifier = notifier
        self.cfg = cfg_alerts
        self.snapshot_provider = snapshot_provider  # 사진을 가져오는 함수 (없으면 글만)
        self.on_alert = on_alert                    # 알림 직후 호출 (영상 클립 저장용)

    def handle(self, findings: list[Finding], now: float) -> list[Finding]:
        """제한을 통과한 알림만 보내고, 보낸 목록을 돌려줍니다. 모든 판단은 DB에 기록합니다."""
        sent = []
        for f in findings:
            last = self.db.last_alert_ts(f.rule)
            if last is not None and now - last < self.cfg["rule_cooldown_hours"] * 3600:
                continue  # 같은 알림을 이미 최근에 보냄 → 기록도 생략
            if self.db.alert_count(_local_midnight(now)) >= self.cfg["max_alerts_per_day"]:
                self.db.add_alert(now, f.rule, f.message, "suppressed")
                print(f"[알림 제한] 오늘 최대 횟수 도달, 기록만 함: {f.message}")
                continue
            status = self._deliver(f.message, now)
            self.db.add_alert(now, f.rule, f.message, status)
            if status in ("sent", "console"):
                sent.append(f)
                if self.on_alert:
                    self.on_alert(now)
        return sent

    def _deliver(self, message: str, now: float) -> str:
        stamp = datetime.fromtimestamp(now).strftime("%m/%d %H:%M")
        text = f"[고양이 모니터 {stamp}]\n{message}"
        print(f"\n🔔 {text}\n")
        if not self.notifier.enabled:
            return "console"
        photo = self.snapshot_provider() if (self.cfg.get("send_photo") and self.snapshot_provider) else None
        ok = self.notifier.send_photo(photo, text) if photo else self.notifier.send_message(text)
        return "sent" if ok else "failed"
