import type { Task, Workspace } from "../../shared/model";
import { Empty } from "../../shared/UI";

type Metrics = { precision: number | null; recall: number | null };
export type RiskReport = {
  horizon: number;
  min_samples: number;
  projects: {
    project_id: number;
    samples: number;
    evaluation: {
      training: number;
      holdout: number;
      network: Metrics;
      baseline: Metrics;
    } | null;
  }[];
  flagged: { task_id: number; score: number }[];
};

const percent = new Intl.NumberFormat("ru", {
  style: "percent",
  maximumFractionDigits: 0,
});
const format = (value: number | null) =>
  value === null ? "—" : percent.format(value);

export function DeadlineRisk({
  report,
  projects,
  tasks,
  open,
  demo,
}: {
  report: RiskReport;
  projects: Workspace["projects"];
  tasks: Task[];
  open: (task: Task) => void;
  demo: boolean;
}) {
  if (demo) {
    return (
      <section className="content-box">
        <h2>Прогноз риска просрочки</h2>
        <Empty>Прогноз обучается на истории рабочих проектов. Демоданные исключены.</Empty>
      </section>
    );
  }
  const taskById = new Map(tasks.map((task) => [task.id, task]));
  const ready = report.projects.some((project) => project.evaluation);
  return (
    <section className="content-box">
      <h2>Прогноз риска просрочки</h2>
      <p className="analytics-note">
        Оценка по снимку за {report.horizon} календарных дня до срока. В списке
        задачи с оценкой модели от 50%.
      </p>
      {report.flagged.map(({ task_id, score }) => {
        const task = taskById.get(task_id);
        return task && (
          <button type="button" className="analytics-task" key={task_id} onClick={() => open(task)}>
            PL-{task.id} · {task.title} <small>{percent.format(score)}</small>
          </button>
        );
      })}
      {ready && report.flagged.length === 0 && (
        <Empty>По заданным фильтрам задач с повышенным риском пока нет.</Empty>
      )}
      {report.projects.map(({ project_id, samples, evaluation }) => {
        const name = projects.find((project) => project.id === project_id)?.name;
        if (!evaluation) {
          return (
            <p className="analytics-note" key={project_id}>
              {name} · {samples} размеченных задач. Для обучения и проверки
              требуется от {report.min_samples} задач и примеры обоих исходов
              в разных периодах.
            </p>
          );
        }
        return (
          <details className="analytics-details" key={project_id}>
            <summary>{name} · Качество прогноза</summary>
            <p className="analytics-note">
              Обучение — {evaluation.training} задач. Проверка на более
              позднем периоде — {evaluation.holdout} задач.
            </p>
            <div className="analytics-table">
              <table>
                <thead><tr><th>Метод</th><th>Верные среди предупреждений</th><th>Обнаружено просрочек</th></tr></thead>
                <tbody>
                  <tr><th scope="row">Нейросеть</th><td>{format(evaluation.network.precision)}</td><td>{format(evaluation.network.recall)}</td></tr>
                  <tr><th scope="row">Правило «К выполнению»</th><td>{format(evaluation.baseline.precision)}</td><td>{format(evaluation.baseline.recall)}</td></tr>
                </tbody>
              </table>
            </div>
          </details>
        );
      })}
    </section>
  );
}
