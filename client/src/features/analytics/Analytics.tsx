import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../shared/api";
import {
  shortDate,
  priorities,
  stages,
  stageKeys,
  type Task,
  type Status,
  type Workspace,
} from "../../shared/model";
import { Empty, ErrorLine } from "../../shared/UI";
import { TaskList } from "../boards/Board";
import { DeadlineRisk, type RiskReport } from "./DeadlineRisk";
import "./analytics.css";

type Counts = Record<string, number>;
type History = {
  weeks: {
    start: string;
    created: number;
    completed: number;
    dated: number;
    on_time: number;
  }[];
  durations: Partial<
    Record<Status, { samples: number; median: number; p90: number }>
  >;
  late_completions: Counts;
  review_returns: Counts;
  reopened: Counts;
  review_exits: number;
  done_tasks: number;
  deadline_risk: RiskReport;
};

const number = new Intl.NumberFormat("ru", { maximumFractionDigits: 1 });
const total = (counts: Counts) =>
  Object.values(counts).reduce((sum, n) => sum + n, 0);

function HistoricalMetrics({
  history,
  tasks,
  open,
}: {
  history: History;
  tasks: Task[];
  open: (task: Task) => void;
}) {
  const { weeks, durations } = history;
  const maximum = Math.max(
    1,
    ...weeks.flatMap((week) => [week.created, week.completed]),
  );
  const dated = weeks.reduce((sum, week) => sum + week.dated, 0);
  const onTime = weeks.reduce((sum, week) => sum + week.on_time, 0);
  const undated = weeks.reduce(
    (sum, week) => sum + week.completed - week.dated,
    0,
  );
  const reports = [
    { title: "Завершения после срока", counts: history.late_completions },
    { title: "Возвраты с проверки в работу", counts: history.review_returns },
    { title: "Переоткрытия", counts: history.reopened },
  ];
  return (
    <>
      <section className="content-box">
        <h2>Поток задач по неделям</h2>
        <p className="analytics-note">
          Восемь недель, включая текущую. Каждый переход в «Готово» считается
          отдельным завершением.
        </p>
        <div className="analytics-table">
          <table>
            <thead>
              <tr>
                <th>Неделя с</th>
                <th>Создано</th>
                <th>Завершено</th>
                <th>В срок</th>
              </tr>
            </thead>
            <tbody>
              {weeks.map((week) => (
                <tr key={week.start}>
                  <th scope="row">{shortDate(week.start)}</th>
                  <td>
                    <div className="analytics-bar">
                      <meter
                        aria-label="Создано"
                        min={0}
                        max={maximum}
                        value={week.created}
                      />
                      {week.created}
                    </div>
                  </td>
                  <td>
                    <div className="analytics-bar">
                      <meter
                        aria-label="Завершено"
                        min={0}
                        max={maximum}
                        value={week.completed}
                      />
                      {week.completed}
                    </div>
                  </td>
                  <td>
                    {week.dated
                      ? `${number.format((100 * week.on_time) / week.dated)}% (${week.on_time}/${week.dated})`
                      : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="analytics-note">
          За весь период в срок{" "}
          {dated
            ? `${number.format((100 * onTime) / dated)}% (${onTime}/${dated})`
            : "—"}
          . Завершений без срока — {undated}.
        </p>
      </section>
      <section className="content-box">
        <h2>Время на этапах</h2>
        <p className="analytics-note">
          В часах. Учитываются выходы из этапа за последние восемь недель с
          известным временем входа.
        </p>
        <div className="analytics-table">
          <table>
            <thead>
              <tr>
                <th>Этап</th>
                <th>Интервалы</th>
                <th>Медиана</th>
                <th>90-й перцентиль</th>
              </tr>
            </thead>
            <tbody>
              {stageKeys.map((status) => {
                const entry = durations[status];
                return (
                  <tr key={status}>
                    <th scope="row">{stages[status]}</th>
                    <td>{entry?.samples ?? 0}</td>
                    <td>{entry ? number.format(entry.median) : "—"}</td>
                    <td>{entry ? number.format(entry.p90) : "—"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
      <section className="content-box">
        <h2>Возвраты и просроченные завершения</h2>
      <p className="analytics-note">
        С проверки в работу — {history.review_exits
          ? number.format(100 * total(history.review_returns) / history.review_exits) + "%"
          : "—"} от выходов из проверки. Переоткрыто — {history.done_tasks
          ? number.format(100 * Object.keys(history.reopened).length / history.done_tasks) + "%"
          : "—"} от задач с зафиксированным статусом «Готово» в периоде.
      </p>
        {reports.map(({ title, counts }) => (
          <details className="analytics-details" key={title}>
            <summary>
              {title} · {total(counts)}
            </summary>
            {total(counts) === 0 && <Empty>Событий за период нет</Empty>}
            {tasks
              .filter((task) => counts[task.id])
              .map((task) => (
                <button
                  type="button"
                  className="analytics-task"
                  key={task.id}
                  onClick={() => open(task)}
                >
                  PL-{task.id} · {task.title} <small>{counts[task.id]}</small>
                </button>
              ))}
          </details>
        ))}
      </section>
    </>
  );
}

export function Analytics({
  workspace,
  open,
}: {
  workspace: Workspace;
  open: (task: Task) => void;
}) {
  const [project, setProject] = useState("");
  const [assignee, setAssignee] = useState("");
  const [priority, setPriority] = useState("");
  const [drilldown, setDrilldown] = useState("overdue");
  const teamId = workspace.projects.find(
    (item) => String(item.id) === project,
  )?.team_id;
  const members = [
    ...new Map(
      workspace.members
        .filter((member) => teamId === undefined || member.team_id === teamId)
        .map((member) => [member.id, member]),
    ).values(),
  ];
  const filters = new URLSearchParams();
  if (project) filters.set("project_id", project);
  if (assignee) filters.set("assignee_id", assignee);
  if (priority) filters.set("priority", priority);
  const history = useQuery({
    queryKey: ["analytics", filters.toString()],
    queryFn: () => api<History>("/analytics?" + filters),
    refetchInterval: 15000,
  });
  const tasks = workspace.tasks.filter(
    (task) =>
      (!project || String(task.project_id) === project) &&
      (!assignee || String(task.assignee_id ?? 0) === assignee) &&
      (!priority || task.priority === priority),
  );
  const upcoming = new Date(workspace.today + "T00:00:00Z");
  upcoming.setUTCDate(upcoming.getUTCDate() + 6);
  const lastDay = upcoming.toISOString().slice(0, 10);
  const active = tasks.filter((task) => task.status !== "done");
  const dueSoon = (task: Task) =>
    task.due !== null && task.due >= workspace.today && task.due <= lastDay;
  const overdue = active.filter(
    (task) => task.due && task.due < workspace.today,
  );
  const deadlineGroups = [
    { id: "overdue", title: "Просрочено", rows: overdue },
    {
      id: "week",
      title: "Срок в ближайшие 7 дней",
      rows: active.filter(dueSoon),
    },
    {
      id: "undated",
      title: "Без срока",
      rows: active.filter((task) => !task.due),
    },
  ];
  const overdueDays = (task: Task) =>
    (Date.parse(workspace.today) - Date.parse(task.due ?? workspace.today)) /
    86400000;
  const groups = [
    ...deadlineGroups,
    ...[
      [1, 3],
      [4, 7],
      [8, Infinity],
    ].map(([start, end]) => ({
      id: String(start),
      title: Number.isFinite(end)
        ? `Просрочка ${start}–${end} дн.`
        : "Просрочка 8+ дн.",
      rows: overdue.filter(
        (task) => overdueDays(task) >= start && overdueDays(task) <= end,
      ),
    })),
  ];
  const drillRows = [
    ...(groups.find((group) => group.id === drilldown)?.rows ?? []),
  ].sort((a, b) => (a.due ?? "").localeCompare(b.due ?? ""));
  return (
    <div className="stack analytics">
      <div className="content-box analytics-filters">
        <label>
          Проект
          <select
            value={project}
            onChange={(event) => {
              setProject(event.target.value);
              setAssignee("");
            }}
          >
            <option value="">Все проекты</option>
            {workspace.projects.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Исполнитель
          <select
            value={assignee}
            onChange={(event) => setAssignee(event.target.value)}
          >
            <option value="">Все исполнители</option>
            <option value="0">Без исполнителя</option>
            {members.map((person) => (
              <option key={person.id} value={person.id}>
                {person.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Приоритет
          <select
            value={priority}
            onChange={(event) => setPriority(event.target.value)}
          >
            <option value="">Все приоритеты</option>
            {Object.entries(priorities).map(([id, name]) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </select>
        </label>
      </div>
      <section className="content-box">
        <h2>Сроки открытых задач</h2>
        <div className="analytics-chips">
          {groups.map((group) => (
            <button
              key={group.id}
              type="button"
              aria-pressed={drilldown === group.id}
              onClick={() => setDrilldown(group.id)}
            >
              {group.title} <strong>{group.rows.length}</strong>
            </button>
          ))}
        </div>
        <TaskList
          tasks={drillRows}
          members={members}
          today={workspace.today}
          open={open}
        />
      </section>
      <section className="content-box">
        <h2>Задачи по этапам</h2>
        <p className="analytics-note">Всего задач — {tasks.length}.</p>
        {stageKeys.map((status) => {
          const count = tasks.filter((task) => task.status === status).length;
          return (
            <div className="chart-row" key={status}>
              <span>{stages[status]}</span>
              <progress
                aria-label={stages[status]}
                value={count}
                max={tasks.length || 1}
              />
              <b>{count}</b>
            </div>
          );
        })}
      </section>
      <section className="content-box">
        <h2>Нагрузка команды</h2>
        <div className="analytics-table">
          <table>
            <thead>
              <tr>
                <th>Исполнитель</th>
                <th>Открыто</th>
                <th>В работе</th>
                <th>На проверке</th>
                <th>Срок до 7 дней</th>
              </tr>
            </thead>
            <tbody>
              {[...members, { id: 0, name: "Без исполнителя" }]
                .filter((person) => !assignee || String(person.id) === assignee)
                .map((person) => {
                  const rows = active.filter(
                    (task) => (task.assignee_id ?? 0) === person.id,
                  );
                  return (
                    <tr key={person.id}>
                      <th scope="row">
                        <button
                          type="button"
                          className="analytics-link"
                          onClick={() => setAssignee(String(person.id))}
                        >
                          {person.name}
                        </button>
                      </th>
                      <td>{rows.length}</td>
                      <td>
                        {rows.filter((task) => task.status === "active").length}
                      </td>
                      <td>
                        {rows.filter((task) => task.status === "review").length}
                      </td>
                      <td>{rows.filter(dueSoon).length}</td>
                    </tr>
                  );
                })}
            </tbody>
          </table>
        </div>
      </section>
      {history.data && (
        <DeadlineRisk
          report={history.data.deadline_risk}
          projects={workspace.projects}
          tasks={tasks}
          open={open}
          demo={workspace.me.demo}
        />
      )}
      <p className="analytics-note">
        Фильтры применяются по текущим полям задач. История переходов и сроков
        накапливается с момента обновления. Создания могут учитываться по
        прежнему журналу.
      </p>
      {history.isPending && <p role="status">Загружаем историю…</p>}
      <ErrorLine error={history.error} />
      {history.data && (
        <HistoricalMetrics history={history.data} tasks={tasks} open={open} />
      )}
    </div>
  );
}
