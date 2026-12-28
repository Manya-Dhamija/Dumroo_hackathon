import time

import pytest
from fastapi.testclient import TestClient

from teachback.demo import NOTE, PRESCRIPTION, build
from teachback.logbook import problems
from teachback.model import OfflineModel
from teachback.server import create_app


class Slow(OfflineModel):
    def explain(self, *args):
        time.sleep(0.3)
        return super().explain(*args)


def finish(client):
    for _ in range(200):
        state = client.get("/api/state").json()
        if not state["busy"]:
            return state
        time.sleep(0.05)
    raise AssertionError("card did not finish")


def dashboard(model=None):
    model = model or OfflineModel()
    return TestClient(create_app(*build(model), model), base_url="http://127.0.0.1:8000")


@pytest.fixture
def client():
    return dashboard()


def test_a_card_needs_a_person_to_release_it(client):
    client.post("/api/run", json={"text": PRESCRIPTION})
    state = finish(client)
    assert [i["verified"] for i in state["items"]] == [True, True, True, False] and state["decision"] is None
    assert client.post("/api/decide", json={"release": True}).json()["decision"] == "released"
    assert client.post("/api/decide", json={"release": False}).status_code == 409


def test_a_card_with_nothing_verified_cannot_be_released(client):
    client.post("/api/run", json={"text": "Tab. Dolo 650 SOS for fever"})
    assert not finish(client)["items"][0]["verified"]
    assert client.post("/api/decide", json={"release": True}).status_code == 409


def test_nothing_can_be_released_before_work_is_done():
    client = dashboard(Slow())
    assert client.post("/api/decide", json={"release": True}).status_code == 409
    client.post("/api/run", json={"text": PRESCRIPTION})
    assert client.post("/api/decide", json={"release": True}).status_code == 409
    assert client.post("/api/run", json={"text": PRESCRIPTION}).status_code == 409
    finish(client)


def test_stopping_all_agents_halts_a_running_card():
    client = dashboard(Slow())
    client.post("/api/run", json={"text": PRESCRIPTION})
    client.post("/api/stop", json={})
    state = finish(client)
    assert not any(i["verified"] for i in state["items"]) and state["halted"]
    client.post("/api/resume", json={})
    client.post("/api/run", json={"text": NOTE})
    assert finish(client)["items"][0]["verified"]


def test_bad_requests_are_refused(client):
    assert client.post("/api/stop", json={"agent": "Nobody"}).status_code == 404
    assert client.post("/api/attack/nothing", json={}).status_code == 404
    assert client.post("/api/run", json={"text": "short"}).status_code == 422
    assert client.post("/api/run", json={"text": "Tab. A 1-0-0\n" * 11}).status_code == 422


def test_challenge_reports_what_happened(client):
    report = client.post("/api/challenge", json={"text": "Take 9 tablets twice a day for 5 days after food."}).json()
    assert report["survived"] and report["after"] < report["before"]


def test_dashboard_never_shows_the_trap_reading_as_the_real_one(client):
    for _ in range(10):  # the order of the two readings is random
        client.post("/api/run", json={"text": NOTE})
        item = finish(client)["items"][0]
        assert item["verified"] and item["heard"] == item["note_facts"] == item["dose"]


def test_other_websites_cannot_press_the_buttons(client):
    client.post("/api/run", json={"text": PRESCRIPTION})
    finish(client)
    rebound = client.post("/api/decide", json={"release": True}, headers={"Host": "evil.example"})
    plain_form = client.post("/api/decide", content='{"release": true}', headers={"Content-Type": "text/plain"})
    assert rebound.status_code == 400 and plain_form.status_code == 422
    assert client.get("/api/state").json()["decision"] is None


def test_the_whole_record_can_be_saved_and_checked(client):
    for _ in range(2):  # more entries than the dashboard shows
        client.post("/api/run", json={"text": PRESCRIPTION})
        state = finish(client)
    record = client.get("/api/record").json()
    assert problems(record) == [] and record["network_key"].startswith(state["key"])
    assert len(record["entries"]) == state["entries"] > len(state["log"])


def test_the_card_is_also_in_hindi_only_where_it_was_verified(client):
    client.post("/api/run", json={"text": PRESCRIPTION})
    items = finish(client)["items"]
    assert [bool(i["hindi"]) for i in items] == [i["verified"] for i in items]


def test_the_page_and_its_files_load(client):
    page = client.get("/").text
    for file in ("css/base.css", "css/responsive.css", "page.js", "attacks.js", "app.js"):
        assert f"/static/{file}" in page and client.get(f"/static/{file}").status_code == 200


def test_a_person_can_give_a_second_chance_only_where_it_is_needed(client):
    assert client.post("/api/second-chance", json={"agent": "Asha"}).status_code == 409
    assert client.post("/api/second-chance", json={}).status_code == 422
    client.app.state.board.network.fault(None, "Asha", "proof")
    assert next(a for a in client.get("/api/state").json()["agents"] if a["name"] == "Asha")["shut_out"]
    agents = client.post("/api/second-chance", json={"agent": "Asha"}).json()["agents"]
    assert not next(a for a in agents if a["name"] == "Asha")["shut_out"]


def test_the_browser_never_mixes_old_and_new_files(client):
    for path in ("/", "/static/app.js", "/static/card.js", "/static/map.js", "/static/player.js", "/static/page.js", "/static/attacks.js", "/static/css/base.css", "/static/css/responsive.css", "/static/fonts/anek-latin.woff2"):
        response = client.get(path)
        assert response.status_code == 200 and response.headers["cache-control"] == "no-cache"


def test_a_wrong_click_can_be_undone_and_stays_in_the_log(client):
    assert client.post("/api/undo").status_code == 409  # nothing decided yet
    client.post("/api/run", json={"text": PRESCRIPTION})
    finish(client)
    client.post("/api/decide", json={"release": False})
    state = client.post("/api/undo").json()
    assert state["decision"] is None
    assert [e["action"] for e in state["log"][:2]] == ["took back a decision", "rejected the card"]
    assert client.post("/api/decide", json={"release": True}).json()["decision"] == "released"


def test_stopping_an_agent_later_does_not_change_the_finished_replay(client):
    client.post("/api/run", json={"text": PRESCRIPTION})
    told = finish(client)["story"]
    state = client.post("/api/stop", json={"agent": "Asha"}).json()
    assert told and state["story"] == told
