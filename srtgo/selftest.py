"""매일 미리 점검(현범 12-14 "예상 못한 단계마다 묻는 것 그만"). 쓰기 전에 고장을 먼저 찾는다.

실제 코레일 웹 목록을 한 번 조회해 열차 줄을 전부 읽는지 본다(예매는 하지 않는다).
고장이면 오너에게 한 줄 알리고, 레노버 고치기 줄(tasks_lenovo.md)에 할 일을 올려 push 한다.
"""

import logging
import os
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path

log = logging.getLogger("srtgo.bot")

EVERY_SECONDS = 12 * 3600
STATE_FILE = "selftest.json"
ROUTE = ("서울", "부산", 9)   # 열차가 늘 많은 길(내일 09시 이후)
QUEUE = Path(os.environ.get("SRTGO_FIX_QUEUE", r"C:\shb-gpt\queue\tasks_lenovo.md"))


def check(today=None):
    """(문제 없음 True/False, 설명). 통로가 다른 일로 바쁘면 (None, 이유)."""
    from . import human_client as hc

    day = ((today or datetime.now()) + timedelta(days=1)).strftime("%Y%m%d")
    dep, arr, hour = ROUTE
    try:
        data = hc.fetch_list(dep, arr, day, hour)
    except hc.HumanFetchError as ex:
        if "아직 끝나지 않았습니다" in str(ex):
            return None, "통로 사용 중"
        return False, "조회 실패: %s" % str(ex)[:300]
    except Exception as ex:   # 점검이 봇을 죽이면 안 된다
        return False, "조회 오류: %s: %s" % (type(ex).__name__, str(ex)[:300])
    rows = data.get("rows") or []
    parsed = hc.parse_rows(rows, day)
    if not rows:
        return False, "%s→%s %s 열차 목록이 0줄(화면이 바뀌었거나 조회가 안 됨)" % (dep, arr, day)
    if len(parsed) < len(rows):
        return False, "%s→%s %s 열차 %d줄 중 %d줄만 읽음(목록 화면 모양이 바뀜)" % (dep, arr, day, len(rows), len(parsed))
    if hc.read_people(data.get("ppl")) is None:
        return False, "화면의 인원(총 N명)을 못 읽음(예매 때 인원을 맞출 수 없음)"
    return True, "%d줄 모두 읽음" % len(rows)


def queue_fix(why):
    """레노버 고치기 줄에 올리고 push. 실패해도 조용히 넘긴다(알림은 따로 간다)."""
    if not QUEUE.exists():
        return False
    line = ("- [ ] %s [직접지시][급함][셸허용 스크래핑] srtgo 매일 점검 고장(운영PC 자동 보고): %s. "
            "저장소 shbshb99/srtgo 가지 claude/srtgo-ktx-compatibility-7gczbc. 운영PC 의 마지막 조회 결과 HTML 은 "
            "C:\\shb-run\\tmp\\human_fetch\\korail\\search_*.html. 원인(코레일 화면 변화)을 찾아 human_client.py 를 고치고 "
            "시험을 더한 뒤 updates/ 에 새 버전을 올려 push 한다(운영PC 는 자동 설치). 결제 버튼은 누르지 않는다.\n"
            % (datetime.now().strftime("%m-%d %H:%M"), why))
    try:
        repo = QUEUE.parents[1]
        subprocess.run(["git", "-C", str(repo), "pull", "-q"], timeout=60, capture_output=True)
        with QUEUE.open("a", encoding="utf-8") as f:
            f.write(line)
        subprocess.run(["git", "-C", str(repo), "add", str(QUEUE)], timeout=30, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "queue: srtgo 매일 점검 고장 자동 보고"],
                       timeout=30, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "push", "-q"], timeout=90, capture_output=True)
        return True
    except Exception as ex:
        log.warning("고치기 줄 올리기 실패: %s", ex)
        return False


def due(home, now=None):
    from .updater import read_json
    last = (read_json(Path(home) / STATE_FILE) or {}).get("at", 0)
    return (now or time.time()) - float(last) >= EVERY_SECONDS


def mark(home, ok, why, now=None):
    from .updater import write_json
    write_json(Path(home) / STATE_FILE, {"at": now or time.time(), "ok": ok, "why": why})
