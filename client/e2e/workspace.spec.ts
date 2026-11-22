import { expect, test } from "@playwright/test";

test("демо, задача, календарь и сохранение темы", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await page.getByRole("button", { name: "Открыть демодоску" }).click();
  await expect(
    page.getByRole("heading", { name: "Разработка PlanT" }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Создать задачу", exact: true })
    .click();
  const editor = page.getByRole("complementary", { name: "Карточка задачи" });
  await editor
    .getByLabel("Название", { exact: true })
    .fill("Проверка календаря");
  await editor
    .getByLabel("Срок", { exact: true })
    .fill(new Date().toLocaleDateString("sv-SE"));
  await editor.getByRole("button", { name: "Создать задачу" }).click();
  const card = page
    .getByRole("button", { name: "Проверка календаря", exact: true })
    .first();
  await expect(card).toBeVisible();
  await card.click();
  await editor.getByLabel("Статус").selectOption("review");
  await editor.getByRole("button", { name: "Сохранить" }).click();
  await expect(
    page
      .getByRole("region", { name: "На проверке" })
      .getByRole("button", { name: "Проверка календаря", exact: true }),
  ).toBeVisible();
  await page
    .locator(".tabs")
    .getByRole("button", { name: "Календарь" })
    .click();
  await expect(
    page.locator(".fc-event-title").filter({ hasText: "Проверка календаря" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Тёмная тема" }).click();
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  expect(errors).toEqual([]);
});
