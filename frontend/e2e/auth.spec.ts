import { expect, test } from "@playwright/test";

test("register, auth guard, log in, draft, simulate, results", async ({ page }) => {
  const username = `smoke_${Date.now().toString(36)}`;
  const password = "smoke-password-1";

  await page.goto("/register");
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Email").fill(`${username}@example.com`);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Register" }).click();
  await expect(page.getByRole("heading", { name: "New game" })).toBeVisible();

  await page.evaluate(() => localStorage.clear());
  await page.goto("/games/new");
  await expect(page).toHaveURL("/login?next=%2Fgames%2Fnew");

  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page).toHaveURL("/games/new");
  await expect(page.getByRole("heading", { name: "New game" })).toBeVisible();

  await page.getByLabel("Number of teams").selectOption("4");
  await page.getByRole("button", { name: "Start game" }).click();
  await expect(page.getByRole("heading", { name: "Draft" })).toBeVisible();

  await page.getByRole("button", { name: "Reroll season" }).click();
  await expect(page.getByText("Rerolls used: 1 of")).toBeVisible();

  const roster = page.getByRole("region", { name: "My roster" });
  const positions = ["QB", "RB", "RB", "WR", "WR", "TE", "RB", "WR", "K"];
  for (const [i, position] of positions.entries()) {
    await page.getByLabel("Position").selectOption(position);
    await expect(
      page
        .getByRole("row")
        .filter({ hasNot: page.getByRole("cell", { name: position, exact: true }) }),
    ).toHaveCount(1); // header row only: the filtered pool has loaded
    await page
      .getByRole("row")
      .filter({ has: page.getByRole("cell", { name: position, exact: true }) })
      .getByRole("button", { name: /^Draft / })
      .first()
      .click();
    await expect(roster.getByText("Empty")).toHaveCount(positions.length - i - 1);
  }

  await page.getByRole("button", { name: "Simulate season" }).click();
  await expect(page).toHaveURL(/\/games\/\d+\/results$/);
  await expect(page.getByText(/^Champion: \S/)).toBeVisible();
});
