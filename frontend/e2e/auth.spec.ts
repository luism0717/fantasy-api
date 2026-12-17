import { expect, test } from "@playwright/test";

test("register, auth guard, log in, draft, simulate, results", async ({ page }) => {
  const username = `smoke_${Date.now().toString(36)}`;
  const password = "smoke-password-1";

  await test.step("register", async () => {
    await page.goto("/register");
    await page.getByLabel("Username").fill(username);
    await page.getByLabel("Email").fill(`${username}@example.com`);
    await page.getByLabel("Password").fill(password);
    await page.getByRole("button", { name: "Register" }).click();
    await expect(page.getByRole("heading", { name: "New game" })).toBeVisible();
  });

  await test.step("auth guard and log in", async () => {
    await page.context().clearCookies();
    await page.goto("/games/new");
    await expect(page).toHaveURL("/login?next=%2Fgames%2Fnew");

    await page.getByLabel("Username").fill(username);
    await page.getByLabel("Password").fill(password);
    await page.getByRole("button", { name: "Log in" }).click();
    await expect(page).toHaveURL("/games/new");
    await expect(page.getByRole("heading", { name: "New game" })).toBeVisible();
  });

  await test.step("create game and reroll", async () => {
    await page.getByLabel("Number of teams").selectOption("4");
    await page.getByRole("button", { name: "Start game" }).click();
    await expect(page.getByRole("heading", { name: "Draft", exact: true })).toBeVisible();

    await page.getByRole("button", { name: "Reroll season" }).click();
    await expect(page.getByText("Rerolls used: 1 of")).toBeVisible();
  });

  await test.step("draft a full roster", async () => {
    const pool = page.getByRole("region", { name: "Player pool" });
    const roster = page.getByRole("region", { name: "My roster" });
    // QB, 2 RB, 2 WR, TE, then RB/WR into the flex slots, K
    const positions = ["QB", "RB", "RB", "WR", "WR", "TE", "RB", "WR", "K"];
    for (const [i, position] of positions.entries()) {
      await page
        .getByRole("group", { name: "Position" })
        .getByRole("button", { name: position, exact: true })
        .click();
      const posCell = page.getByRole("cell", { name: position, exact: true });
      // The pool is cached per filter, so the first row can be a player drafted since it was fetched.
      // The server rejects that pick, so retry until a pick request succeeds.
      await expect(async () => {
        const [response] = await Promise.all([
          page.waitForResponse(
            (r) => r.request().method() === "POST" && r.url().endsWith("/picks"),
            { timeout: 3000 },
          ),
          pool
            .getByRole("row")
            .filter({ has: posCell })
            .first()
            .getByRole("button", { name: /^Draft / })
            .click({ timeout: 3000 }),
        ]);
        expect(response.ok()).toBe(true);
      }).toPass();
      await expect(roster.getByText("Empty", { exact: true })).toHaveCount(
        positions.length - i - 1,
      );
    }
  });

  await test.step("simulate and see a champion", async () => {
    await page.getByRole("button", { name: "Simulate season" }).click();
    await expect(page).toHaveURL(/\/games\/\d+\/results$/);
    await expect(page.getByText(/^Champion: \S/)).toBeVisible();
  });
});
