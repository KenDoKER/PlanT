import { useState, type FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { CheckSquare, Plus, Send, Trash2, X } from "lucide-react";
import { api, useWrite } from "../../shared/api";
import { Avatar, Button, ErrorLine } from "../../shared/UI";
import {
  priorities,
  stageKeys,
  stages,
  type Activity,
  type Member,
  type Task,
  type TaskFields,
  type Status,
} from "../../shared/model";

export interface Selection {
  task?: Task;
  status: Status;
  projectId: number;
}
export function TaskEditor({
  selection,
  members,
  close,
}: {
  selection: Selection;
  members: Member[];
  close: () => void;
}) {
  const { task, projectId } = selection;
  const [draft, setDraft] = useState<TaskFields>(() => ({
    title: task?.title || "",
    description: task?.description || "",
    status: task?.status || selection.status,
    priority: task?.priority || "medium",
    assignee_id: task?.assignee_id ?? null,
    due: task?.due || null,
    checklist: task?.checklist || [],
  }));
  const [item, setItem] = useState(""),
    [message, setMessage] = useState("");
  const save = useWrite(close),
    comment = useWrite(() => setMessage(""));
  const activity = useQuery({
    queryKey: ["activity", task?.id],
    queryFn: () => api<Activity[]>(`/tasks/${task!.id}/activity`),
    enabled: !!task,
    refetchInterval: 15000,
  });
  const patch = <K extends keyof TaskFields>(key: K, value: TaskFields[K]) =>
    setDraft((old) => ({ ...old, [key]: value }));
  function submit(e: FormEvent) {
    e.preventDefault();
    const data = {
      ...draft,
      checklist: item.trim()
        ? [...draft.checklist, { text: item.trim(), done: false }]
        : draft.checklist,
    };
    save.mutate(
      task
        ? {
            path: `/tasks/${task.id}`,
            method: "PUT",
            data: { ...data, version: task.version },
          }
        : { path: `/projects/${projectId}/tasks`, data },
    );
  }
  function addItem() {
    if (item.trim() && draft.checklist.length < 50) {
      patch("checklist", [
        ...draft.checklist,
        { text: item.trim(), done: false },
      ]);
      setItem("");
    }
  }
  return (
    <aside className="detail" aria-label="Карточка задачи">
      <div className="detail-top">
        <span className="eyebrow">
          {task ? `PL-${task.id}` : "Новая задача"}
        </span>
        <button
          className="icon-btn"
          onClick={close}
          aria-label="Закрыть карточку"
        >
          <X />
        </button>
      </div>
      <form onSubmit={submit} className="editor">
        <label>
          Название
          <input
            required
            autoFocus
            maxLength={120}
            value={draft.title}
            onChange={(e) => patch("title", e.target.value)}
            placeholder="Название задачи"
          />
        </label>
        <label>
          Описание
          <textarea
            rows={2}
            maxLength={6000}
            value={draft.description}
            onChange={(e) => patch("description", e.target.value)}
            placeholder="Что нужно сделать?"
          />
        </label>
        <div className="form-pair">
          <label>
            Статус
            <select
              value={draft.status}
              onChange={(e) => patch("status", e.target.value as Status)}
            >
              {stageKeys.map((s) => (
                <option value={s} key={s}>
                  {stages[s]}
                </option>
              ))}
            </select>
          </label>
          <label>
            Приоритет
            <select
              value={draft.priority}
              onChange={(e) =>
                patch("priority", e.target.value as TaskFields["priority"])
              }
            >
              {Object.entries(priorities).map(([v, n]) => (
                <option value={v} key={v}>
                  {n}
                </option>
              ))}
            </select>
          </label>
        </div>
        <div className="form-pair">
          <label>
            Исполнитель
            <select
              value={draft.assignee_id ?? ""}
              onChange={(e) =>
                patch("assignee_id", Number(e.target.value) || null)
              }
            >
              <option value="">Не назначен</option>
              {members.map((m) => (
                <option value={m.id} key={m.id}>
                  {m.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Срок
            <input
              type="date"
              value={draft.due || ""}
              onChange={(e) => patch("due", e.target.value || null)}
            />
          </label>
        </div>
        <div className="section-label">
          <CheckSquare size={17} />
          <strong>Чек-лист</strong>
          <span>
            {draft.checklist.filter((c) => c.done).length}/
            {draft.checklist.length}
          </span>
        </div>
        {draft.checklist.map((c, i) => (
          <div className="check-row" key={i}>
            <label>
              <input
                type="checkbox"
                checked={c.done}
                onChange={() =>
                  patch(
                    "checklist",
                    draft.checklist.map((r, j) =>
                      i === j ? { ...r, done: !r.done } : r,
                    ),
                  )
                }
              />
              <span className={c.done ? "crossed" : ""}>{c.text}</span>
            </label>
            <button
              type="button"
              className="icon-btn"
              aria-label="Удалить пункт"
              onClick={() =>
                patch(
                  "checklist",
                  draft.checklist.filter((_, j) => i !== j),
                )
              }
            >
              <Trash2 size={14} />
            </button>
          </div>
        ))}
        <div className="input-action">
          <input
            aria-label="Новый пункт"
            maxLength={120}
            value={item}
            onChange={(e) => setItem(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                addItem();
              }
            }}
            placeholder="Добавить пункт"
          />
          <button type="button" aria-label="Добавить пункт" onClick={addItem}>
            <Plus size={16} />
          </button>
        </div>
        <ErrorLine error={save.error} />
        <Button disabled={save.isPending}>
          {task ? "Сохранить" : "Создать задачу"}
        </Button>
      </form>
      {task && (
        <section className="history">
          <h3>Активность</h3>
          <form
            className="input-action"
            onSubmit={(e) => {
              e.preventDefault();
              if (message.trim())
                comment.mutate({
                  path: `/tasks/${task.id}/comments`,
                  data: { body: message },
                });
            }}
          >
            <input
              aria-label="Комментарий"
              value={message}
              maxLength={2000}
              onChange={(e) => setMessage(e.target.value)}
              placeholder="Написать комментарий"
            />
            <button
              aria-label="Отправить"
              disabled={!message.trim() || comment.isPending}
            >
              <Send size={16} />
            </button>
          </form>
          <ErrorLine error={comment.error || activity.error} />
          {activity.data?.map((a) => {
            const p = members.find((m) => m.id === a.author_id);
            return (
              <div className="activity" key={a.id}>
                <Avatar person={p} small />
                <div>
                  <b>{p?.name}</b>
                  <small>
                    {new Date(a.created).toLocaleString("ru", {
                      day: "numeric",
                      month: "short",
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
                  </small>
                  <p>{a.body}</p>
                </div>
              </div>
            );
          })}
        </section>
      )}
    </aside>
  );
}
