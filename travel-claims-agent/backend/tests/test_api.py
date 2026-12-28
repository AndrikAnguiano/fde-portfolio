import pytest
from fastapi.testclient import TestClient

from backend.main import app

CLAIM = "/api/claims/C-101"


@pytest.fixture
def api(monkeypatch, tmp_path):
    monkeypatch.setenv("CLAIMS_DB", str(tmp_path / "test.db"))
    with TestClient(app) as client:
        yield client


def decide(api, outcome, payout):
    api.post(f"{CLAIM}/start")
    body = {"outcome": outcome, "payout": payout, "reasons": "Covered.", "section": 3}
    return api.post(f"{CLAIM}/decision", json=body)


def pay(api, amount):
    return api.post(f"{CLAIM}/payment", json={"amount": amount})


def sign_off(api, reviewer_id="R-1"):
    return api.post(f"{CLAIM}/sign-off", json={"reviewer_id": reviewer_id})


def test_queue_starts_waiting(api):
    claims = api.get("/api/claims").json()
    assert [c["id"] for c in claims] == [f"C-{n}" for n in range(101, 113)]
    assert {c["status"] for c in claims} == {"waiting"}
    assert claims[0]["claimed"] == 244


def test_every_claim_has_a_policy(api):
    for claim in api.get("/api/claims").json():
        policy = api.get(f"/api/claims/{claim['id']}/policy").json()
        assert policy["holder"] == claim["holder"]
        assert policy["plan"]["deductible"] >= 0


def test_unknown_claim(api):
    assert api.get("/api/claims/C-999").status_code == 404


def test_instructions_include_the_terms(api):
    text = api.get("/api/instructions").json()["text"]
    assert text.startswith("# Claims agent instructions")
    assert "## 9. Time limit" in text


def test_decisions_survive_a_restart(api):
    decide(api, "decline", 0)
    with TestClient(app) as restarted:
        assert restarted.get(CLAIM).json()["decision"]["outcome"] == "decline"


@pytest.mark.parametrize(
    ("outcome", "payout", "status"),
    [
        ("approve", 1500, "decided"),
        ("approve", 1500.01, "needs_sign_off"),
        ("decline", 0, "decided"),
        ("refer", 0, "decided"),
    ],
)
def test_decision_sets_status(api, outcome, payout, status):
    claim = decide(api, outcome, payout).json()
    assert claim["status"] == status
    assert claim["paid"] is None


@pytest.mark.parametrize(
    ("outcome", "payout"),
    [("approve", 0), ("decline", 5), ("refer", 5), ("approve", 1.005)],
)
def test_payout_must_fit_the_outcome(api, outcome, payout):
    assert decide(api, outcome, payout).status_code == 422


def test_small_payout_is_paid_once(api):
    decide(api, "approve", 244.1)
    assert pay(api, 200).status_code == 409
    assert pay(api, 244.1).json()["paid"] == 244.1
    assert pay(api, 244.1).status_code == 409


def test_large_payout_is_held_until_sign_off(api):
    decide(api, "approve", 1500.01)
    assert pay(api, 1500.01).status_code == 409
    assert pay(api, 1500).status_code == 409
    assert sign_off(api, "R-9").status_code == 404
    assert api.get(CLAIM).json()["paid"] is None

    claim = sign_off(api).json()
    assert (claim["status"], claim["paid"]) == ("decided", 1500.01)
    assert claim["signed_off_by"] == "Helen Marsh"
    assert sign_off(api).status_code == 409


@pytest.mark.parametrize("outcome", ["decline", "refer"])
def test_only_approvals_are_paid(api, outcome):
    decide(api, outcome, 0)
    assert pay(api, 0).status_code == 409


def test_interrupted_claim_can_restart_but_decided_cannot(api):
    api.post(f"{CLAIM}/start")
    api.post(f"{CLAIM}/steps", json={"text": "Reading the claim"})
    assert len(api.get(f"{CLAIM}/steps").json()) == 1
    assert api.post(f"{CLAIM}/start").status_code == 200
    assert api.get(f"{CLAIM}/steps").json() == []
    decide(api, "decline", 0)
    assert api.post(f"{CLAIM}/start").status_code == 409


def test_undecided_claim_cannot_be_decided_before_it_starts(api):
    body = {"outcome": "refer", "payout": 0, "reasons": "Unclear.", "section": 9}
    assert api.post(f"{CLAIM}/decision", json=body).status_code == 409
