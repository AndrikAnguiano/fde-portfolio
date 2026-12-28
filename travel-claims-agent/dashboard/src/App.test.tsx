import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Claim } from "./api";
import { App } from "./App";

const waiting: Claim = {
  id: "C-101",
  holder: "Lena Fischer",
  kind: "medical",
  title: "Clinic visit",
  happened_on: "2026-03-11",
  place: "Oslo, Norway",
  filed_on: "2026-03-20",
  story: "I slipped on the ice.",
  items: [{ name: "Treatment", amount: 1840 }],
  claimed: 1840,
  documents: [{ name: "Bill", text: "Paid in full." }],
  status: "waiting",
  decision: null,
  signed_off_by: null,
  paid: null,
};

const held: Claim = {
  ...waiting,
  status: "needs_sign_off",
  decision: {
    outcome: "approve",
    payout: 1800,
    reasons: "Urgent treatment is covered.",
    section: 6,
  },
};

let api: Record<string, unknown>;

beforeEach(() => {
  api = {
    "/api/claims": [waiting],
    "/api/claims/C-101": waiting,
    "/api/claims/C-101/steps": [
      { id: 1, text: "Reading the claim", at: "2026-04-01T10:00:00Z" },
    ],
    "/api/claims/C-101/policy": {
      id: "P-501",
      plan: { name: "Plus", deductible: 40, item_limit: 400 },
      options: [],
      trip: {
        to: "Oslo, Norway",
        from_date: "2026-03-09",
        to_date: "2026-03-15",
        cost: 1900,
      },
      past_claims: [],
    },
    "/api/reviewers": [{ id: "R-1", name: "Helen Marsh" }],
    "/api/instructions": { text: "Decide claims." },
  };
  vi.stubGlobal("fetch", (path: string) =>
    Promise.resolve(
      path in api
        ? Response.json(api[path])
        : new Response(null, { status: 409 }),
    ),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function open(page: string) {
  window.location.hash = page;
  render(<App />);
}

it("shows each claim's status and decision in the queue", async () => {
  api["/api/claims"] = [waiting, { ...held, id: "C-102" }];
  open("");
  const row = (await screen.findByText("C-102")).closest("tr");
  if (!row) throw new Error("C-102 is not in a row");
  expect(within(row).getByText("Needs sign-off")).toBeDefined();
  expect(within(row).getByText("Approved")).toBeDefined();
  expect(within(row).getByText("$1,800.00")).toBeDefined();
});

it("says when the service is down", async () => {
  api = {};
  open("");
  expect(await screen.findByRole("alert")).toBeDefined();
});

it("shows a claim with its evidence, policy and activity", async () => {
  open("C-101");
  for (const text of [
    "Not decided yet.",
    "I slipped on the ice.",
    "Paid in full.",
    "Reading the claim",
    "Policy P-501",
  ])
    expect(await screen.findByText(text)).toBeDefined();
});

it("needs a named reviewer to sign off, and reports a failure", async () => {
  api["/api/claims/C-101"] = held;
  open("C-101");
  const button = await screen.findByRole("button");
  expect(button).toHaveProperty("disabled", true);
  await screen.findByRole("option", { name: "Helen Marsh" });
  fireEvent.change(screen.getByRole("combobox"), { target: { value: "R-1" } });
  expect(button).toHaveProperty("disabled", false);
  fireEvent.click(button);
  expect(await screen.findByText(/sign-off failed/)).toBeDefined();
});

it("shows the agent's prompt", async () => {
  open("prompt");
  expect(await screen.findByText("Decide claims.")).toBeDefined();
});
