import asyncio

from srtgo import human_client as hc
from srtgo import selftest
from tests.test_human_client import ROW_1214, ROW_SOON


def _fake(monkeypatch, data):
    monkeypatch.setattr(hc, "fetch_list", lambda *a: data)


def test_check_ok_and_broken(monkeypatch):
    _fake(monkeypatch, {"rows": [ROW_1214, ROW_SOON], "ppl": "총 1명"})
    assert selftest.check()[0] is True
    _fake(monkeypatch, {"rows": [ROW_1214, "<li class='tckList'>새 모양</li>"], "ppl": "총 1명"})
    ok, why = selftest.check()
    assert ok is False and "1줄만" in why
    _fake(monkeypatch, {"rows": [], "ppl": "총 1명"})
    assert selftest.check()[0] is False
    _fake(monkeypatch, {"rows": [ROW_1214], "ppl": ""})
    assert selftest.check()[0] is False


def test_busy_is_skipped(monkeypatch):
    def busy(*a):
        raise hc.HumanFetchError("앞의 통로 호출이 아직 끝나지 않았습니다. 잠시 뒤 다시 눌러 주세요")
    monkeypatch.setattr(hc, "fetch_list", busy)
    assert selftest.check()[0] is None


def test_due_and_mark(tmp_path):
    assert selftest.due(tmp_path)
    selftest.mark(tmp_path, True, "x", now=1000)
    assert not selftest.due(tmp_path, now=1000 + 3600)
    assert selftest.due(tmp_path, now=1000 + selftest.EVERY_SECONDS)


def test_queue_fix_writes_line(monkeypatch, tmp_path):
    q = tmp_path / "queue" / "tasks_lenovo.md"
    q.parent.mkdir()
    q.write_text("", encoding="utf-8")
    monkeypatch.setattr(selftest, "QUEUE", q)
    monkeypatch.setattr(selftest.subprocess, "run", lambda *a, **k: None)
    assert selftest.queue_fix("목록 0줄")
    assert "srtgo 매일 점검 고장" in q.read_text(encoding="utf-8")
