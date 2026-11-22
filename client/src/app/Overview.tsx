import { CalendarDays } from "lucide-react";
import { Avatar, Empty } from "../shared/UI";
import { Notifications } from "../features/notifications/Notifications";
import {
  shortDate,
  type Member,
  type Workspace,
  type Task,
} from "../shared/model";

export function Overview({
  w,
  members,
  tasks,
  open,
}: {
  w: Workspace;
  members: Member[];
  tasks: Task[];
  open: (t: Task) => void;
}) {
  const end = new Date(w.today + "T12:00:00Z");
  end.setUTCDate(end.getUTCDate() + 6);
  const upcoming = tasks
    .filter(
      (t) =>
        t.status !== "done" &&
        t.due &&
        t.due >= w.today &&
        t.due <= end.toISOString().slice(0, 10),
    )
    .sort((a, b) => a.due!.localeCompare(b.due!));
  return (
    <aside className="overview">
      <section>
        <h3>
          Команда <span>{members.length}</span>
        </h3>
        {members.map((m) => (
          <div className="member" key={m.id}>
            <Avatar person={m} />
            <div>
              <b>{m.name}</b>
              <small>{m.role === "owner" ? "Руководитель" : "Участник"}</small>
            </div>
            <span className="workload" title="Назначено задач">
              {tasks.filter((t) => t.assignee_id === m.id).length}
            </span>
          </div>
        ))}
      </section>
      <section>
        <h3>Ближайшие сроки</h3>
        {!upcoming.length ? (
          <Empty>На ближайшие 7 дней задач нет</Empty>
        ) : (
          upcoming.slice(0, 4).map((t) => (
            <button key={t.id} className="upcoming" onClick={() => open(t)}>
              <CalendarDays size={16} />
              <strong>{t.title}</strong>
              <small>{shortDate(t.due!)}</small>
            </button>
          ))
        )}
      </section>
      <section>
        <h3>Уведомления</h3>
        <Notifications w={w} open={open} compact />
      </section>
    </aside>
  );
}
