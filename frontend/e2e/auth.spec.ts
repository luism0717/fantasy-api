import { expect, test } from "@playwright/test";

test("register, auth guard, log in", async ({ page }) => {
  const id = Date.now().toString(36);
  const username = `smoke_${id}`;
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
});
