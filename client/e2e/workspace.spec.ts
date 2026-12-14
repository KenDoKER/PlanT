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

test("руководитель может отменить или подтвердить удаление проекта", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Открыть демодоску" }).click();
  const project = page.getByRole("heading", { name: "Разработка PlanT" });
  const remove = page.getByRole("button", { name: "Удалить проект" });
  await expect(project).toBeVisible();
  await remove.click();
  const dialog = page.getByRole("dialog", { name: "Удалить проект?" });
  await expect(dialog).toContainText("Разработка PlanT");
  await expect(dialog.getByRole("button", { name: "Отмена" })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await expect(project).toBeVisible();
  await remove.click();
  await dialog.getByRole("button", { name: "Удалить проект" }).click();
  await expect(page.getByRole("heading", { name: "Маркетинг" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Разработка PlanT" })).toHaveCount(0);
  for (const name of ["Маркетинг", "Релиз 1.0"]) {
    await expect(page.getByRole("heading", { name })).toBeVisible();
    await remove.click();
    await expect(dialog).toContainText(name);
    await dialog.getByRole("button", { name: "Удалить проект" }).click();
    await expect(dialog).toHaveCount(0);
  }
  await expect(page.getByText("У вас пока нет проектов")).toBeVisible();
  await page.reload();
  await expect(page.getByText("У вас пока нет проектов")).toBeVisible();
});
