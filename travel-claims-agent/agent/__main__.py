"""Work the claims named on the command line, or every waiting claim."""

import sys

from agent.main import get, run


def main(claim_ids: list[str]) -> None:
    waiting = [c["id"] for c in get("/api/claims") if c["status"] == "waiting"]
    for claim_id in claim_ids or waiting:
        run(claim_id)
        decision = get(f"/api/claims/{claim_id}")["decision"]
        result = (
            f"{decision['outcome']} ${decision['payout']:,.2f}"
            if decision
            else "no decision"
        )
        print(f"{claim_id}: {result}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
