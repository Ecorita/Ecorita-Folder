"""catmon 을 창 없이 실행하고, 종료되면 30초 뒤 다시 시작합니다 (작업 스케줄러용).

출력은 data/catmon.log 에 남습니다.
"""
import subprocess
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
PY = BASE / ".venv" / "Scripts" / "python.exe"
LOG = BASE / "data" / "catmon.log"

while True:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as log:
        log.write(f"\n=== start {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n")
        log.flush()
        code = subprocess.call(
            [str(PY), "-X", "utf8", "-u", "-m", "catmon", "run"],
            cwd=BASE, stdout=log, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        log.write(f"=== exit code {code} at {time.strftime('%Y-%m-%d %H:%M:%S')}, restart in 30s ===\n")
    time.sleep(30)
