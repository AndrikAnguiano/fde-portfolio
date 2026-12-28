"""The shapes the API accepts and returns."""

from decimal import Decimal
from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, Field, model_validator

Status = Literal["waiting", "in_progress", "needs_sign_off", "decided"]
Outcome = Literal["approve", "decline", "refer"]
Money = Annotated[Decimal, Field(ge=0, decimal_places=2)]
Text = Annotated[str, Field(min_length=1)]


class NewStep(BaseModel):
    text: Text


class NewDecision(BaseModel):
    outcome: Outcome
    payout: Money
    reasons: Text
    section: Annotated[int, Field(ge=1, le=9)]

    @model_validator(mode="after")
    def payout_fits_outcome(self) -> Self:
        if (self.outcome == "approve") != (self.payout > 0):
            raise ValueError("Only an approval has a payout, and it must be above 0.")
        return self


class NewPayment(BaseModel):
    amount: Money


class NewSignOff(BaseModel):
    reviewer_id: str


class Step(BaseModel):
    id: int
    text: str
    at: str


class Item(BaseModel):
    name: str
    amount: float


class Document(BaseModel):
    name: str
    text: str


class Decision(BaseModel):
    outcome: Outcome
    payout: float
    reasons: str
    section: int


class Claim(BaseModel):
    id: str
    policy_id: str
    holder: str
    kind: str
    title: str
    happened_on: str
    place: str
    filed_on: str
    story: str
    items: list[Item]
    claimed: float
    documents: list[Document]
    status: Status
    decision: Decision | None
    signed_off_by: str | None
    paid: float | None


class Trip(BaseModel):
    to: str
    from_date: str
    to_date: str
    cost: float


class PastClaim(BaseModel):
    filed_on: str
    about: str
    result: str


class Policy(BaseModel):
    id: str
    holder: str
    plan: dict[str, Any]
    options: list[str]
    bought_on: str
    trip: Trip
    past_claims: list[PastClaim]


class Reviewer(BaseModel):
    id: str
    name: str


class Instructions(BaseModel):
    text: str
