import { useState } from "react";
import {
  signOff,
  useFeed,
  type Claim,
  type Policy,
  type Reviewer,
  type Step,
} from "./api";
import { date, money, Tag, words } from "./labels";

function SignOffForm({ claimId }: { claimId: string }) {
  const { data: reviewers = [] } = useFeed<Reviewer[]>("/api/reviewers");
  const [reviewer, setReviewer] = useState("");
  const [state, setState] = useState<"ready" | "sending" | "failed">("ready");

  const submit = async () => {
    setState("sending");
    try {
      await signOff(claimId, reviewer);
    } catch {
      setState("failed");
    }
  };

  return (
    <div className="sign-off">
      <p>This payout is held until a reviewer signs it off.</p>
      <label>
        Reviewer{" "}
        <select
          value={reviewer}
          onChange={(event) => {
            setReviewer(event.target.value);
          }}
        >
          <option value="">Select</option>
          {reviewers.map(({ id, name }) => (
            <option key={id} value={id}>
              {name}
            </option>
          ))}
        </select>
      </label>
      <button
        disabled={!reviewer || state === "sending"}
        onClick={() => void submit()}
      >
        Sign off and pay
      </button>
      {state === "failed" && (
        <p role="alert">The sign-off failed. Please try again.</p>
      )}
    </div>
  );
}

function Decision({ claim }: { claim: Claim }) {
  const { decision } = claim;
  return (
    <section className="card">
      <h2>Decision</h2>
      {!decision && <p className="quiet">Not decided yet.</p>}
      {decision && (
        <>
          <p className="verdict">
            <Tag value={decision.outcome} />
            {decision.outcome === "approve" && money(decision.payout)}
          </p>
          <p>{decision.reasons}</p>
          <p className="quiet">Policy terms, section {decision.section}</p>
          {claim.signed_off_by && <p>Signed off by {claim.signed_off_by}</p>}
          {claim.paid !== null && <p>Paid {money(claim.paid)}</p>}
          {claim.status === "needs_sign_off" && (
            <SignOffForm claimId={claim.id} />
          )}
        </>
      )}
    </section>
  );
}

function Activity({ claimId }: { claimId: string }) {
  const { data: steps = [] } = useFeed<Step[]>(`/api/claims/${claimId}/steps`);
  return (
    <section className="card">
      <h2>Agent activity</h2>
      {steps.length === 0 && <p className="quiet">Nothing yet.</p>}
      <ol>
        {steps.map((step) => (
          <li key={step.id}>
            <time>{new Date(step.at).toLocaleTimeString("en-US")}</time>
            {step.text}
          </li>
        ))}
      </ol>
    </section>
  );
}

function PolicyCard({ claimId }: { claimId: string }) {
  const { data } = useFeed<Policy>(`/api/claims/${claimId}/policy`);
  if (!data) return null;
  const { plan, trip } = data;
  const rows = [
    ["Plan", plan.name],
    ["Options", data.options.join(", ") || "None"],
    ["Trip", `${trip.to}, ${date(trip.from_date)} to ${date(trip.to_date)}`],
    ["Trip cost", money(trip.cost)],
    ["Item limit", money(plan.item_limit)],
    ["Deductible", money(plan.deductible)],
    [
      "Past claims",
      data.past_claims.map((c) => `${c.about} (${c.result})`).join("; ") ||
        "None",
    ],
  ];
  return (
    <section className="card">
      <h2>Policy {data.id}</h2>
      <table>
        <tbody>
          {rows.map(([name, value]) => (
            <tr key={name}>
              <th>{name}</th>
              <td>{value}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

export function ClaimView({ claimId }: { claimId: string }) {
  const { data: claim, error } = useFeed<Claim>(`/api/claims/${claimId}`);
  if (!claim)
    return error ? <p role="alert">This claim could not be loaded.</p> : null;
  return (
    <>
      <a href="#">All claims</a>
      <h1>{claim.title}</h1>
      <p className="verdict">
        <Tag value={claim.status} />
        <span>
          {claim.id}, {claim.holder}, {words(claim.kind).toLowerCase()}
        </span>
      </p>
      <div className="split">
        <div>
          <Decision claim={claim} />
          <Activity claimId={claimId} />
        </div>
        <div>
          <section className="card">
            <h2>Claim</h2>
            <p className="quiet">
              {claim.place}, {date(claim.happened_on)}
            </p>
            <p>{claim.story}</p>
            <table>
              <tbody>
                {claim.items.map((item) => (
                  <tr key={item.name}>
                    <td>{item.name}</td>
                    <td className="number">{money(item.amount)}</td>
                  </tr>
                ))}
                <tr>
                  <th>Total</th>
                  <td className="number">{money(claim.claimed)}</td>
                </tr>
              </tbody>
            </table>
          </section>
          <section className="card">
            <h2>Documents</h2>
            {claim.documents.map((document) => (
              <div key={document.name}>
                <h3>{document.name}</h3>
                <p>{document.text}</p>
              </div>
            ))}
          </section>
          <PolicyCard claimId={claimId} />
        </div>
      </div>
    </>
  );
}
