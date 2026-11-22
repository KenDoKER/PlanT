import { Bell, CalendarClock, MessageSquare } from "lucide-react";
import { Empty, ErrorLine } from "../../shared/UI";
import { useWrite } from "../../shared/api";
import { type Notice, type Task, type Workspace } from "../../shared/model";

export function noticeTitle(n: Notice) {
  return (
    {
      comment: "Новый комментарий",
      assigned: "Назначение задачи",
      overdue: "Просроченный срок",
      deadline: "Напоминание о сроке",
      changed: "Задача обновлена",
      created: "Новая задача",
    }[n.kind] || "Уведомление"
  );
}
export function Notifications({
  w,
  open,
  compact = false,
}: {
  w: Workspace;
  open: (t: Task) => void;
  compact?: boolean;
}) {
  const write = useWrite();
  const rows = compact ? w.notices.slice(0, 1) : w.notices;
  return (
    <>
      <ErrorLine error={write.error} />
      {rows.length === 0 ? (
        <Empty>Пока нет уведомлений</Empty>
      ) : (
        rows.map((n) => {
          const t = w.tasks.find((task) => task.id === n.task_id);
          const Icon =
            n.kind === "comment"
              ? MessageSquare
              : n.kind === "deadline" || n.kind === "overdue"
                ? CalendarClock
                : Bell;
          return (
            <button
              key={n.id}
              className={"notice " + (n.is_read ? "read" : "")}
              onClick={() => {
                if (!n.is_read) write.mutate({ path: `/notices/${n.id}/read` });
                if (t) open(t);
              }}
            >
              <span className="notice-icon">
                <Icon size={18} />
              </span>
              <span>
                <b>{noticeTitle(n)}</b>
                <small>
                  PL-{n.task_id} · {t?.title}
                </small>
                <span>{n.body}</span>
              </span>
              {!n.is_read && <i aria-label="Не прочитано" />}
            </button>
          );
        })
      )}
    </>
  );
}
