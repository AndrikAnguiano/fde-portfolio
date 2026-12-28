import { useEffect, useState } from "react";

export type Status = "waiting" | "in_progress" | "needs_sign_off" | "decided";
export type Outcome = "approve" | "decline" | "refer";

export interface Claim {
  id: string;
  holder: string;
  kind: string;
  title: string;
  happened_on: string;
  place: string;
  filed_on: string;
  story: string;
  items: { name: string; amount: number }[];
  claimed: number;
  documents: { name: string; text: string }[];
  status: Status;
  decision: {
    outcome: Outcome;
    payout: number;
    reasons: string;
    section: number;
  } | null;
  signed_off_by: string | null;
  paid: number | null;
}

export interface Policy {
  id: string;
  plan: { name: string; deductible: number; item_limit: number };
  options: string[];
  trip: { to: string; from_date: string; to_date: string; cost: number };
  past_claims: { filed_on: string; about: string; result: string }[];
}

export interface Step {
  id: number;
  text: string;
  at: string;
}

export interface Reviewer {
  id: string;
  name: string;
}

interface Feed<T> {
  data?: T;
  error: boolean;
}

/** Read from the API now and every two seconds after. */
export function useFeed<T>(path: string): Feed<T> {
  const [feed, setFeed] = useState<Feed<T>>({ error: false });

  useEffect(() => {
    const abort = new AbortController();
    const load = async () => {
      try {
        const response = await fetch(path, { signal: abort.signal });
        if (!response.ok) throw new Error(response.statusText);
        setFeed({ data: (await response.json()) as T, error: false });
      } catch {
        if (!abort.signal.aborted)
          setFeed((last) => ({ data: last.data, error: true }));
      }
    };
    void load();
    const timer = setInterval(() => void load(), 2000);
    return () => {
      abort.abort();
      clearInterval(timer);
    };
  }, [path]);

  return feed;
}

export async function signOff(claimId: string, reviewerId: string) {
  const response = await fetch(`/api/claims/${claimId}/sign-off`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ reviewer_id: reviewerId }),
  });
  if (!response.ok) throw new Error("Sign-off refused");
}
