export const stages = {
  planned: "К выполнению",
  active: "В работе",
  review: "На проверке",
  done: "Готово",
} as const;
export const priorities = {
  low: "Низкий",
  medium: "Средний",
  high: "Высокий",
} as const;
export type Status = keyof typeof stages;
export type Priority = keyof typeof priorities;
export interface Person {
  id: number;
  name: string;
  color: string;
}
export interface Member extends Person {
  team_id: number;
  role: "owner" | "member";
}
export interface Team {
  id: number;
  name: string;
}
export interface Project extends Team {
  team_id: number;
  color: string;
}
export interface Check {
  text: string;
  done: boolean;
}
export interface TaskFields {
  title: string;
  description: string;
  due: string | null;
  status: Status;
  priority: Priority;
  assignee_id: number | null;
  checklist: Check[];
}
export interface Task extends TaskFields {
  id: number;
  project_id: number;
  creator_id: number;
  version: number;
  position: number;
  comments: number;
}
export interface Notice {
  id: number;
  task_id: number;
  kind: string;
  body: string;
  is_read: boolean;
  created: string;
}
export interface Activity {
  id: number;
  author_id: number;
  kind: string;
  body: string;
  created: string;
}
export interface Workspace {
  me: Person & { demo: boolean };
  teams: Team[];
  members: Member[];
  projects: Project[];
  tasks: Task[];
  notices: Notice[];
  today: string;
  google_enabled: boolean;
  google_status: string | null;
}
export function shortDate(value: string) {
  return new Intl.DateTimeFormat("ru", { day: "numeric", month: "short" })
    .format(new Date(value.slice(0, 10) + "T12:00:00"))
    .replace(".", "");
}
export function overdue(task: Task, today: string) {
  return !!task.due && task.due < today && task.status !== "done";
}
export function initials(name: string) {
  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((n) => n[0])
    .join("")
    .toUpperCase();
}
export function matches(task: Task, term: string) {
  return (task.title + " PL-" + task.id)
    .toLocaleLowerCase("ru")
    .includes(term.trim().toLocaleLowerCase("ru"));
}
export const stageKeys = Object.keys(stages) as Status[];
