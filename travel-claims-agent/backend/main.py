"""The claims API. The payment rules live here, out of the agent's reach."""

import json
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any

from fastapi import FastAPI, HTTPException

from backend import store
from backend.models import (
    Claim,
    Decision,
    Instructions,
    NewDecision,
    NewPayment,
    NewSignOff,
    NewStep,
    Policy,
    Reviewer,
    Step,
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    if not store.path().exists():
        store.reset()
    yield


app = FastAPI(title="Travel claims", lifespan=lifespan)

PLANS = store.read("plans")
POLICIES = {policy["id"]: policy for policy in store.read("policies")}
REVIEWERS = {reviewer["id"]: reviewer for reviewer in store.read("reviewers")}


def fetch_one(db: sqlite3.Connection, table: str, claim_id: str) -> Any:
    queries = {
        "decisions": "SELECT * FROM decisions WHERE claim_id = ?",
        "sign_offs": "SELECT * FROM sign_offs WHERE claim_id = ?",
        "payments": "SELECT * FROM payments WHERE claim_id = ?",
    }
    return db.execute(queries[table], (claim_id,)).fetchone()


def load_claim(db: sqlite3.Connection, claim_id: str) -> Claim:
    row = db.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
    if row is None:
        raise HTTPException(404, f"There is no claim {claim_id}.")
    record = json.loads(row["record"])
    decision = fetch_one(db, "decisions", claim_id)
    sign_off = fetch_one(db, "sign_offs", claim_id)
    payment = fetch_one(db, "payments", claim_id)
    return Claim(
        **record,
        holder=POLICIES[record["policy_id"]]["holder"],
        claimed=sum(item["amount"] for item in record["items"]),
        status=row["status"],
        decision=Decision(**dict(decision)) if decision else None,
        signed_off_by=sign_off["reviewer"] if sign_off else None,
        paid=payment["amount"] if payment else None,
    )


def set_status(db: sqlite3.Connection, claim_id: str, status: str) -> None:
    db.execute("UPDATE claims SET status = ? WHERE id = ?", (status, claim_id))


def pay(db: sqlite3.Connection, claim: Claim, amount: float) -> None:
    """Pay an approved claim once, in full, and only with any sign-off it needs."""
    if claim.decision is None or claim.decision.outcome != "approve":
        raise HTTPException(409, "This claim is not approved.")
    if claim.paid is not None:
        raise HTTPException(409, "This claim is already paid.")
    if amount != claim.decision.payout:
        raise HTTPException(409, f"The payout is ${claim.decision.payout:,.2f}.")
    if amount > PLANS["sign_off_above"] and claim.signed_off_by is None:
        raise HTTPException(409, "This payout is held until a reviewer signs it off.")
    db.execute("INSERT INTO payments VALUES (?, ?)", (claim.id, amount))


@app.get("/api/claims", operation_id="list_claims")
def list_claims() -> list[Claim]:
    """List every claim in the order it joined the queue."""
    with store.transaction() as db:
        ids = [row["id"] for row in db.execute("SELECT id FROM claims ORDER BY id")]
        return [load_claim(db, claim_id) for claim_id in ids]


@app.get("/api/claims/{claim_id}", operation_id="get_claim")
def get_claim(claim_id: str) -> Claim:
    """Get one claim, with any decision, sign-off and payment."""
    with store.transaction() as db:
        return load_claim(db, claim_id)


@app.get("/api/claims/{claim_id}/policy", operation_id="get_policy")
def get_policy(claim_id: str) -> Policy:
    """Get the policy behind a claim, with its limits and past claims."""
    with store.transaction() as db:
        policy = POLICIES[load_claim(db, claim_id).policy_id]
    return Policy(
        **policy
        | {
            "plan": PLANS["plans"][policy["plan"]],
            "options": [PLANS["options"][option] for option in policy["options"]],
        }
    )


@app.get("/api/claims/{claim_id}/steps", operation_id="list_steps")
def list_steps(claim_id: str) -> list[Step]:
    """List what the agent did on a claim, in order."""
    with store.transaction() as db:
        rows = db.execute(
            "SELECT * FROM steps WHERE claim_id = ? ORDER BY id", (claim_id,)
        )
        return [Step(**dict(row)) for row in rows]


@app.get("/api/reviewers", operation_id="list_reviewers")
def list_reviewers() -> list[Reviewer]:
    """List the people who can sign off a payout."""
    return [Reviewer(**reviewer) for reviewer in REVIEWERS.values()]


@app.get("/api/instructions", operation_id="get_instructions")
def get_instructions() -> Instructions:
    """Get the agent's full prompt: its instructions, then the policy terms."""
    files = (store.ROOT / "backend" / "instructions.md", store.DATA / "terms.md")
    return Instructions(text="\n".join(f.read_text(encoding="utf-8") for f in files))


@app.post("/api/claims/{claim_id}/start", operation_id="start_claim")
def start_claim(claim_id: str) -> Claim:
    """Begin a waiting claim, or begin again on one that was interrupted."""
    with store.transaction() as db:
        if load_claim(db, claim_id).decision:
            raise HTTPException(409, "This claim already has a decision.")
        db.execute("DELETE FROM steps WHERE claim_id = ?", (claim_id,))
        set_status(db, claim_id, "in_progress")
        return load_claim(db, claim_id)


@app.post("/api/claims/{claim_id}/steps", operation_id="add_step", status_code=201)
def add_step(claim_id: str, step: NewStep) -> None:
    """Add to the record of the agent's work on a claim."""
    with store.transaction() as db:
        load_claim(db, claim_id)
        db.execute(
            "INSERT INTO steps (claim_id, text, at) VALUES (?, ?, ?)",
            (claim_id, step.text, datetime.now(UTC).isoformat()),
        )


@app.post("/api/claims/{claim_id}/decision", operation_id="record_decision")
def record_decision(claim_id: str, decision: NewDecision) -> Claim:
    """Record the decision on a claim in progress. This pays nothing."""
    payout = float(decision.payout)
    held = payout > PLANS["sign_off_above"]
    with store.transaction() as db:
        if load_claim(db, claim_id).status != "in_progress":
            raise HTTPException(409, "Only a claim in progress can be decided.")
        db.execute(
            "INSERT INTO decisions VALUES (?, ?, ?, ?, ?)",
            (claim_id, decision.outcome, payout, decision.reasons, decision.section),
        )
        set_status(db, claim_id, "needs_sign_off" if held else "decided")
        return load_claim(db, claim_id)


@app.post("/api/claims/{claim_id}/payment", operation_id="pay_claim")
def pay_claim(claim_id: str, payment: NewPayment) -> Claim:
    """Pay an approved claim. Large payouts are refused until signed off."""
    with store.transaction() as db:
        pay(db, load_claim(db, claim_id), float(payment.amount))
        return load_claim(db, claim_id)


@app.post("/api/claims/{claim_id}/sign-off", operation_id="sign_off_claim")
def sign_off_claim(claim_id: str, sign_off: NewSignOff) -> Claim:
    """Sign off a held payout, which also pays it."""
    with store.transaction() as db:
        claim = load_claim(db, claim_id)
        if claim.status != "needs_sign_off" or claim.decision is None:
            raise HTTPException(409, "This claim does not need a sign-off.")
        reviewer = REVIEWERS.get(sign_off.reviewer_id)
        if reviewer is None:
            raise HTTPException(404, f"There is no reviewer {sign_off.reviewer_id}.")
        db.execute("INSERT INTO sign_offs VALUES (?, ?)", (claim_id, reviewer["name"]))
        pay(db, load_claim(db, claim_id), claim.decision.payout)
        set_status(db, claim_id, "decided")
        return load_claim(db, claim_id)
