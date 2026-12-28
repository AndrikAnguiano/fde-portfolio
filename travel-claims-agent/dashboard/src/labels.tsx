import type { Outcome, Status } from "./api";

const LABELS: Record<Status | Outcome, string> = {
  waiting: "Waiting",
  in_progress: "In progress",
  needs_sign_off: "Needs sign-off",
  decided: "Decided",
  approve: "Approved",
  decline: "Declined",
  refer: "Referred",
};

export function Tag({ value }: { value: Status | Outcome }) {
  return <span className={`tag ${value}`}>{LABELS[value]}</span>;
}

export const money = (amount: number) =>
  amount.toLocaleString("en-US", { style: "currency", currency: "USD" });

export const date = (value: string) =>
  new Date(`${value}T12:00:00`).toLocaleDateString("en-US", {
    dateStyle: "medium",
  });

export const words = (code: string) =>
  code.charAt(0).toUpperCase() + code.slice(1).replaceAll("_", " ");
