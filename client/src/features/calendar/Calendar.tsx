import FullCalendar from "@fullcalendar/react";
import dayGrid from "@fullcalendar/daygrid";
import timeGrid from "@fullcalendar/timegrid";
import ru from "@fullcalendar/core/locales/ru";
import { CalendarSync } from "lucide-react";
import { Button, ErrorLine } from "../../shared/UI";
import { useWrite } from "../../shared/api";
import type { Task, Workspace } from "../../shared/model";

export function Calendar({
  tasks,
  w,
  open,
}: {
  tasks: Task[];
  w: Workspace;
  open: (t: Task) => void;
}) {
  const sync = useWrite((r) => {
    if (r.url) window.location.assign(r.url);
  });
  const status = w.google_status;
  const outcome = new URLSearchParams(location.search).get("google");
  return (
    <section className="calendar-pane">
      <div className="sync">
        <CalendarSync size={20} />
        <div>
          <strong>Google Calendar</strong>
          <small>
            {status === "synced"
              ? "Синхронизировано"
              : status === "retry"
                ? "Повторная попытка запланирована"
                : status
                  ? "Ожидает синхронизации"
                  : w.me.demo
                    ? "Подключение доступно в личном аккаунте"
                    : !w.google_enabled
                      ? "Подключение требует настройки OAuth администратором"
                      : "Сроки назначенных вам задач"}
          </small>
        </div>
        {!w.me.demo && w.google_enabled && (
          <Button
            variant="outline"
            disabled={sync.isPending}
            onClick={() =>
              sync.mutate({
                path: "/calendar/google/" + (status ? "disconnect" : "connect"),
              })
            }
          >
            {status ? "Отключить" : "Подключить"}
          </Button>
        )}
      </div>
      {outcome === "failed" || outcome === "cancelled" ? (
        <p className="error">Подключение Google Calendar не завершено.</p>
      ) : null}
      <ErrorLine error={sync.error} />
      <FullCalendar
        plugins={[dayGrid, timeGrid]}
        locale={ru}
        initialDate={w.today}
        initialView="dayGridMonth"
        height="auto"
        firstDay={1}
        displayEventTime={false}
        headerToolbar={{
          left: "prev,next today",
          center: "title",
          right: "dayGridMonth,dayGridWeek",
        }}
        buttonText={{ today: "Сегодня", month: "Месяц", week: "Неделя" }}
        events={tasks
          .filter((t) => t.due)
          .map((t) => ({
            id: String(t.id),
            title: t.title,
            start: t.due!,
            allDay: true,
            classNames: ["event-" + t.status],
          }))}
        eventClick={(e) => {
          const t = tasks.find((t) => t.id === Number(e.event.id));
          if (t) open(t);
        }}
      />
    </section>
  );
}
