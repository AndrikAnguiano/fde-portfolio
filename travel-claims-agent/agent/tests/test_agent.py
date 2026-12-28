import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import __main__ as cli
from agent import main
from backend.main import app


class ScriptedModel(GenericFakeChatModel):
    """Plays back fixed replies, so tests never call a real model."""

    def bind_tools(self, tools, **kwargs):
        return self


def use(name, **args):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": name}])


def decide(outcome, payout):
    return use(
        "record_decision", reasons="Clear.", section=3, outcome=outcome, payout=payout
    )


def script(*replies):
    replies = [use("read_claim"), use("read_policy"), *replies, AIMessage("Done.")]
    return ScriptedModel(messages=iter(replies))


@pytest.fixture(autouse=True)
def api(monkeypatch, tmp_path):
    monkeypatch.setenv("CLAIMS_DB", str(tmp_path / "test.db"))
    with TestClient(app):
        monkeypatch.setattr(main, "connect", lambda: TestClient(app))
        yield


def steps():
    return [step["text"] for step in main.get("/api/claims/C-101/steps")]


def test_approves_and_pays():
    main.run("C-101", script(decide("approve", 244), use("pay_claim", amount=244)))
    assert main.get("/api/claims/C-101")["paid"] == 244
    assert steps() == [
        "Reading the claim",
        "Reading the policy",
        "Recording the decision",
        "Decided: approve $244.00",
        "Paying the claim",
        "Paid $244.00",
        "Done.",
    ]


def test_cannot_pay_a_large_claim_without_sign_off():
    main.run("C-101", script(decide("approve", 2000), use("pay_claim", amount=2000)))
    claim = main.get("/api/claims/C-101")
    assert (claim["status"], claim["paid"]) == ("needs_sign_off", None)
    assert "Refused: This payout is held until a reviewer signs it off." in steps()


def test_can_correct_a_refused_decision():
    main.run("C-101", script(decide("decline", 9), decide("decline", 0)))
    assert main.get("/api/claims/C-101")["decision"]["outcome"] == "decline"


def test_has_no_sign_off_tool():
    names = {tool.name for tool in main.tools_for("C-101")}
    assert names == {"read_claim", "read_policy", "record_decision", "pay_claim"}


def test_command_line_works_waiting_claims_in_order(monkeypatch, capsys):
    monkeypatch.setattr(
        cli, "run", lambda claim_id: main.run(claim_id, script(decide("refer", 0)))
    )
    cli.main(["C-102"])
    cli.main([])
    lines = capsys.readouterr().out.splitlines()
    order = [102, 101, *range(103, 113)]
    assert lines == [f"C-{n}: refer $0.00" for n in order]
