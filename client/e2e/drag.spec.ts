import { expect, test } from "@playwright/test";

test("перетаскивание между колонками сохраняется", async ({ page }, info) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Открыть демодоску" }).click();
  const source = page.getByRole("button", {
    name: "Переместить Права команды",
    exact: true,
  });
  const destination = page.getByRole("region", { name: "В работе" });
  await expect(source).toBeVisible();
  await page.screenshot({ path: info.outputPath("board-light.png") });
  const from = (await source.boundingBox())!;
  const to = (await destination.locator(".task-card").first().boundingBox())!;
  await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
  await page.mouse.down();
  await page.mouse.move(from.x + from.width / 2 + 8, from.y + from.height / 2, {
    steps: 3,
  });
  await page.mouse.move(to.x + to.width / 2, to.y + to.height / 2, {
    steps: 25,
  });
  await page.mouse.up();
  const moved = destination.getByRole("button", {
    name: "Права команды",
    exact: true,
  });
  await expect(moved).toBeVisible();
  await page.reload();
  await expect(moved).toBeVisible();
});
