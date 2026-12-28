import { expect, test } from "@playwright/test";

test("the queue opens a claim", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("link", { name: /^C-/ })).toHaveCount(12);
  await page.getByRole("link", { name: "C-101" }).click();
  await expect(page.getByText("Not decided yet.")).toBeVisible();
});

test("a large payout is held until a reviewer signs it off", async ({
  page,
  request,
}) => {
  const claim = "/api/claims/C-103";
  await request.post(`${claim}/start`);
  await request.post(`${claim}/decision`, {
    data: { outcome: "approve", payout: 2340, reasons: "Covered.", section: 6 },
  });
  const early = await request.post(`${claim}/payment`, {
    data: { amount: 2340 },
  });
  expect(early.status()).toBe(409);

  await page.goto("/#C-103");
  await page.getByLabel("Reviewer").selectOption("Adaeze Nwosu");
  await page.getByRole("button", { name: "Sign off and pay" }).click();
  await expect(page.getByText("Signed off by Adaeze Nwosu")).toBeVisible();
  await expect(page.getByText("Paid $2,340.00")).toBeVisible();
});
