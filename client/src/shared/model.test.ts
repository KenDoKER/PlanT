import { describe, expect, it } from "vitest";
import { initials, matches, overdue, type Task } from "./model";

const task = {
  id: 15,
  title: "Календарь",
  status: "active",
  due: "2026-11-22",
} as Task;
describe("Карточка задачи", () => {
  it("находит по коду и названию", () => {
    expect(matches(task, " pl-15 ")).toBe(true);
    expect(matches(task, "КАЛЕНД")).toBe(true);
    expect(matches(task, "команда")).toBe(false);
  });
  it("отмечает просрочку только после даты и до завершения", () => {
    expect(overdue(task, "2026-11-22")).toBe(false);
    expect(overdue(task, "2026-11-23")).toBe(true);
    expect(overdue({ ...task, status: "done" }, "2026-11-23")).toBe(false);
  });
  it("формирует инициалы", () => expect(initials(" Мария С. ")).toBe("МС"));
});
