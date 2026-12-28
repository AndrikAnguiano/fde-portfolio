import { useFeed, type Claim, type Status } from "./api";
import { date, money, Tag, words } from "./labels";

const STATUSES: Status[] = [
  "waiting",
  "in_progress",
  "needs_sign_off",
  "decided",
];

export function QueueView() {
  const { data: claims = [], error } = useFeed<Claim[]>("/api/claims");
  return (
    <>
      <h1>Claims</h1>
      {error && <p role="alert">The claims service is not responding.</p>}
      <dl className="summary">
        {STATUSES.map((status) => (
          <div key={status}>
            <dt>
              <Tag value={status} />
            </dt>
            <dd>{claims.filter((claim) => claim.status === status).length}</dd>
          </div>
        ))}
      </dl>
      <div className="card table">
        <table>
          <thead>
            <tr>
              <th>Claim</th>
              <th>Details</th>
              <th>Filed</th>
              <th className="number">Claimed</th>
              <th>Status</th>
              <th>Decision</th>
              <th className="number">Payout</th>
            </tr>
          </thead>
          <tbody>
            {claims.map((claim) => (
              <tr key={claim.id}>
                <td>
                  <a href={`#${claim.id}`}>{claim.id}</a>
                </td>
                <td>
                  {claim.title}
                  <small>
                    {claim.holder}, {words(claim.kind).toLowerCase()}
                  </small>
                </td>
                <td className="nowrap">{date(claim.filed_on)}</td>
                <td className="number">{money(claim.claimed)}</td>
                <td>
                  <Tag value={claim.status} />
                </td>
                <td>
                  {claim.decision && <Tag value={claim.decision.outcome} />}
                </td>
                <td className="number">
                  {claim.decision?.outcome === "approve" &&
                    money(claim.decision.payout)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
