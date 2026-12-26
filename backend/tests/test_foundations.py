"""Regressions that would hit the first handful of real users."""
import threading
import time
from types import SimpleNamespace

import pytest

import rate_limit
from app import create_app
from renderer import worker
from renderer.queue import InProcessQueue


@pytest.fixture(autouse=True)
def _reset_buckets():
    rate_limit.reset_all()
    yield
    rate_limit.reset_all()


def _wait_until(done, timeout=10):
    deadline = time.time() + timeout
    while not done() and time.time() < deadline:
        time.sleep(0.05)
    return done()


def test_many_simultaneous_lessons_do_not_deadlock(monkeypatch):
    """Lessons used to wait for a slot in the same pool they were occupying."""
    monkeypatch.setattr(worker, "_default_queue", InProcessQueue(max_workers=4))
    monkeypatch.setattr(worker, "_planning_queue", InProcessQueue(max_workers=4))
    together = threading.Barrier(4)
    scene = SimpleNamespace(title="t", objective="o", key_elements=[])

    def plan(*args, **kwargs):
        together.wait(timeout=5)
        return SimpleNamespace(scenes=[scene], core_insight="c", lesson_title="L")

    monkeypatch.setattr("agent.lesson_director.narrative_plan", plan)
    monkeypatch.setattr(worker, "_safe_build_scene", lambda *a, **k: [])
    monkeypatch.setattr(worker, "_run_lesson", lambda lesson_id, steps: worker._jobs[lesson_id].update(
        status="done", url="/media/lessons/x.mp4", progress=1.0, stage="done"))

    ids = [worker.submit_direct_lesson(f"q{i}") for i in range(4)]
    assert _wait_until(lambda: all(worker._jobs[i]["status"] == "done" for i in ids))


def test_a_crashing_lesson_reports_an_error(monkeypatch):
    def crash(lesson_id, steps):
        raise OSError("disk full")
    monkeypatch.setattr(worker, "_run_lesson", crash)
    job_id = worker.submit_lesson([])
    assert _wait_until(lambda: worker._jobs[job_id]["status"] == "error")
    assert "disk full" in worker._jobs[job_id]["error"]


def test_jobs_interrupted_by_a_restart_are_failed():
    worker._jobs["interrupted"] = {"status": "pending", "stage": "rendering_1_of_2"}
    worker._jobs["finished"] = {"status": "done", "url": "/media/lessons/x.mp4"}
    worker.fail_interrupted_jobs()
    assert worker._jobs["interrupted"]["status"] == "error"
    assert worker._jobs["finished"]["status"] == "done"


@pytest.mark.parametrize("path", [
    "jobs.db", "data/shares.json", "data/quiz_attempts.json",
    "lessons/pinned_index.json", "lessons/cache_index.json", "collab/logs/room.log", "traces/x.json",
])
def test_media_route_serves_only_videos(client, monkeypatch, path):
    """Private shares and the jobs database live on the same disk as videos."""
    served = []
    monkeypatch.setattr("app.send_from_directory", lambda *a: served.append(a))
    assert client.get(f"/media/{path}").status_code == 404
    assert not served


@pytest.fixture
def limited(monkeypatch):
    def build(**env):
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        return create_app(testing=False).test_client()
    return build


AI_ROUTES = [
    "/breakdown", "/api/ocr", "/api/format-note", "/api/parse-problem", "/api/parse-problem-v2",
    "/api/parse-followup", "/api/parse-leetcode", "/api/breakdown", "/api/quiz",
    "/render", "/api/render-lesson",
]


@pytest.mark.parametrize("route", AI_ROUTES)
def test_every_costly_route_is_limited(limited, route):
    client = limited(LUMEN_LIGHT_RATE_LIMIT="1")
    assert client.post(route, json={}).status_code == 400
    assert client.post(route, json={}).status_code == 429


def test_forged_forwarded_header_does_not_reset_the_limit(limited, mocker):
    mocker.patch("app.submit_direct_lesson", return_value="job")
    client = limited(LUMEN_RATE_LIMIT="1")
    codes = [
        client.post("/api/direct-lesson", json={"question": "x"}, headers={"X-Forwarded-For": f"9.9.9.{i}"}).status_code
        for i in range(2)
    ]
    assert codes == [202, 429]


def test_oversized_uploads_are_refused(client):
    assert client.post("/api/ocr", data=b"x" * (21 * 1024 * 1024), content_type="multipart/form-data").status_code == 413
