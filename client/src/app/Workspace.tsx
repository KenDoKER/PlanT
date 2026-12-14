import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  BarChart3,
  Bell,
  CalendarCheck,
  CalendarDays,
  ChevronRight,
  Columns3,
  Folder,
  Layers,
  List,
  LogOut,
  Menu,
  Moon,
  Plus,
  Search,
  Sun,
  Sparkles,
  Trash2,
  Users,
  X,
} from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { Avatar, Brand, Button, Empty, ErrorLine } from "../shared/UI";
import { api, useWrite } from "../shared/api";
import {
  matches,
  type Project,
  type Status,
  type Task,
  type Workspace as Data,
} from "../shared/model";
import { Board, TaskList } from "../features/boards/Board";
import { Notifications } from "../features/notifications/Notifications";
import { TaskEditor, type Selection } from "../features/tasks/TaskEditor";
import { Teams } from "../features/teams/Teams";
import { Overview } from "./Overview";
import { Analytics } from "../features/analytics/Analytics";
import { ProjectAssistant } from "../features/assistant/ProjectAssistant";

const CalendarView = lazy(() =>
  import("../features/calendar/Calendar").then((module) => ({
    default: module.Calendar,
  })),
);
function Calendar(props: React.ComponentProps<typeof CalendarView>) {
  return (
    <Suspense fallback={<p>Загружаем календарь…</p>}>
      <CalendarView {...props} />
    </Suspense>
  );
}

function DeleteProjectDialog({
  project,
  close,
  onDeleted,
}: {
  project: Project;
  close: () => void;
  onDeleted: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const deletion = useWrite(onDeleted);

  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);

  return (
    <dialog
      ref={ref}
      className="modal delete-project-dialog"
      aria-labelledby="delete-project-title"
      aria-describedby="delete-project-description"
      onCancel={(event) => {
        event.preventDefault();
        if (!deletion.isPending) close();
      }}
    >
      <h2 id="delete-project-title">Удалить проект?</h2>
      <p id="delete-project-description">
        Проект «{project.name}» и все его задачи будут удалены без возможности
        восстановления в PlanT.
      </p>
      <ErrorLine error={deletion.error} />
      <div className="delete-project-actions">
        <Button
          type="button"
          variant="outline"
          autoFocus
          disabled={deletion.isPending}
          onClick={close}
        >
          Отмена
        </Button>
        <Button
          type="button"
          variant="outline"
          className="delete-project-button"
          disabled={deletion.isPending}
          onClick={() =>
            deletion.mutate({ path: `/projects/${project.id}`, method: "DELETE" })
          }
        >
          {deletion.isPending ? "Удаляем…" : "Удалить проект"}
        </Button>
      </div>
    </dialog>
  );
}

const nav = [
  { path: "day", label: "Мой день", icon: CalendarCheck },
  { path: "projects", label: "Проекты", icon: Layers },
  { path: "teams", label: "Команды", icon: Users },
  { path: "calendar", label: "Календарь", icon: CalendarDays },
  { path: "notifications", label: "Уведомления", icon: Bell },
  { path: "analytics", label: "Аналитика", icon: BarChart3 },
];
const tabs = [
  { id: "board", label: "Доска", icon: Columns3 },
  { id: "list", label: "Список", icon: List },
  { id: "calendar", label: "Календарь", icon: CalendarDays },
];

export function Workspace({ w }: { w: Data }) {
  const navigate = useNavigate(),
    location = useLocation(),
    cache = useQueryClient();
  const [, rawPage, rawProject, rawTab] = location.pathname.split("/");
  const page = nav.some((n) => n.path === rawPage) ? rawPage : "projects";
  const project =
    w.projects.find((p) => p.id === Number(rawProject)) || w.projects[0];
  const projectPath = project ? `/projects/${project.id}/board` : "/projects";
  const team = w.teams.find((t) => t.id === project?.team_id);
  const tab = tabs.some((t) => t.id === rawTab) ? rawTab : "board";
  const [selection, setSelection] = useState<Selection | null>(null),
    [search, setSearch] = useState(""),
    [mobile, setMobile] = useState(false),
    [showProject, setShowProject] = useState(false);
  const [newName, setNewName] = useState(""),
    [teamId, setTeamId] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<Project | null>(null);
  const [dark, setDark] = useState(
    () => localStorage.getItem("plant-theme") === "dark",
  );
  const [logoutError, setLogoutError] = useState<Error | null>(null);
  const [assistantProject, setAssistantProject] = useState<number | null>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const owned = w.members.filter((m) => m.id === w.me.id && m.role === "owner");
  const projectWrite = useWrite((r) => {
    setShowProject(false);
    setNewName("");
    go("/projects/" + r.id + "/board");
  });
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.setItem("plant-theme", dark ? "dark" : "light");
  }, [dark]);
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        searchRef.current?.focus();
      }
      if (e.key === "Escape" && !document.querySelector("dialog:modal")) {
        setAssistantProject(null);
        setMobile(false);
        setSelection(null);
        setShowProject(false);
        setSearch("");
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, []);
  function go(path: string, replace = false) {
    setSelection(null);
    setMobile(false);
    setSearch("");
    navigate(path, { replace });
  }
  function open(t: Task) {
    setSearch("");
    setSelection({ task: t, status: t.status, projectId: t.project_id });
  }
  function create(status: Status) {
    if (project) setSelection({ status, projectId: project.id });
  }
  async function logout() {
    try {
      await api("/auth/logout", "POST");
      cache.clear();
      navigate("/");
      await cache.invalidateQueries({ queryKey: ["workspace"] });
      window.location.reload();
    } catch (e) {
      setLogoutError(e as Error);
    }
  }
  const members = w.members.filter((m) => m.team_id === project?.team_id);
  const all = w.tasks.filter((t) => t.project_id === project?.id);
  const unread = w.notices.filter((n) => !n.is_read).length;
  const filtered = search.trim()
    ? w.tasks.filter((t) => matches(t, search))
    : null;
  const title =
    page === "projects"
      ? project?.name || "Проекты"
      : nav.find((n) => n.path === page)!.label;
  const isProject = page === "projects";
  const editorTeam = w.projects.find(
    (p) => p.id === selection?.projectId,
  )?.team_id;
  const viewProps = { tasks: all, members, today: w.today, open, create };
  return (
    <div className="shell">
      {mobile && (
        <button
          className="mobile-shade"
          aria-label="Закрыть меню"
          onClick={() => setMobile(false)}
        />
      )}
      <aside className={"sidebar " + (mobile ? "shown" : "")}>
        <div className="brand-band">
          <Brand />
        </div>
        <div className="side-inner">
          <nav>
            {nav.map((n) => (
              <button
                className={page === n.path ? "selected" : ""}
                key={n.path}
                onClick={() =>
                  go(
                    n.path === "projects"
                      ? projectPath
                      : "/" + n.path,
                  )
                }
              >
                <n.icon />
                {n.label}
                {n.path === "notifications" && unread > 0 && (
                  <span>{unread}</span>
                )}
              </button>
            ))}
          </nav>
          <div className="side-heading">
            Мои проекты
            {owned.length > 0 && (
              <button
                className="icon-btn"
                aria-label="Новый проект"
                onClick={() => {
                  setShowProject(true);
                  setMobile(false);
                }}
              >
                <Plus size={16} />
              </button>
            )}
          </div>
          <div className="project-nav">
            {w.projects.map((p) => (
              <button
                key={p.id}
                className={isProject && p.id === project?.id ? "active" : ""}
                onClick={() => go(`/projects/${p.id}/board`)}
              >
                <i className={p.color} />
                {p.name}
              </button>
            ))}
          </div>
        </div>
        <div className="side-footer">
          <button onClick={() => setDark(!dark)}>
            {dark ? <Sun /> : <Moon />}
            {dark ? "Светлая тема" : "Тёмная тема"}
          </button>
          <button onClick={logout}>
            <LogOut />
            Выйти
          </button>
        </div>
      </aside>
      <header className="topbar">
        <button
          className="icon-btn mobile-menu"
          aria-label="Открыть меню"
          onClick={() => setMobile(true)}
        >
          <Menu />
        </button>
        <span className="masthead">Работаем вместе</span>
        <div className="search-wrap">
          <Search size={18} />
          <input
            aria-label="Поиск задач"
            ref={searchRef}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Поиск задач"
          />
          <kbd>Ctrl K</kbd>
          {filtered && (
            <div className="search-results">
              {filtered.length ? (
                filtered.slice(0, 30).map((t) => (
                  <button key={t.id} onClick={() => open(t)}>
                    <small>PL-{t.id}</small>
                    {t.title}
                  </button>
                ))
              ) : (
                <Empty>Ничего не найдено</Empty>
              )}
            </div>
          )}
        </div>
        <button
          aria-label="Открыть уведомления"
          className="bell icon-btn"
          onClick={() => go("/notifications")}
        >
          <Bell />
          {unread > 0 && <span>{unread}</span>}
        </button>
        <Avatar person={w.me} />
      </header>
      <main className={"main " + (selection && editorTeam ? "has-editor" : "")}>
        <ErrorLine error={logoutError} />
        <div className="breadcrumb">
          <Folder size={14} />
          {isProject ? "Проекты" : "Рабочее пространство"}
          <ChevronRight size={13} />
          <span>{title}</span>
        </div>
        <div className="workspace-grid">
          <section className="work">
            <h1>{title}</h1>
            {isProject && !project && <Empty>У вас пока нет проектов</Empty>}
            {isProject && project && (
              <>
                <div className="project-meta">
                  <span>
                    <Users size={16} />
                    {team?.name}
                  </span>
                  <span className="avatars">
                    {members.slice(0, 4).map((m) => (
                      <Avatar small key={m.id} person={m} />
                    ))}
                  </span>
                  <span>{all.length} задач</span>
                  <span className="active-count">
                    {all.filter((t) => t.status === "active").length} в работе
                  </span>
                </div>
                <div className="toolbar">
                  <div className="tabs">
                    {tabs.map((t) => (
                      <button
                        key={t.id}
                        className={tab === t.id ? "active" : ""}
                        onClick={() => go(`/projects/${project.id}/${t.id}`)}
                      >
                        <t.icon />
                        {t.label}
                      </button>
                    ))}
                  </div>
                  <div className="project-actions">
                    {!w.me.demo && (
                      <Button
                        variant="outline"
                        aria-expanded={assistantProject === project.id}
                        onClick={() =>
                          setAssistantProject(
                            assistantProject === project.id ? null : project.id,
                          )
                        }
                      >
                        <Sparkles size={16} /> ИИ-ассистент
                      </Button>
                    )}
                    <Button onClick={() => create("planned")}>
                      <Plus size={17} />
                      Создать задачу
                    </Button>
                    {owned.some((m) => m.team_id === project.team_id) && (
                      <button
                        type="button"
                        className="icon-btn delete-project-button"
                        aria-label="Удалить проект"
                        title="Удалить проект"
                        onClick={() => setDeleteTarget(project)}
                      >
                        <Trash2 size={17} />
                      </button>
                    )}
                  </div>
                </div>
                {!w.me.demo && assistantProject === project.id && (
                  <ProjectAssistant
                    key={project.id}
                    projectId={project.id}
                    tasks={all}
                    open={open}
                    close={() => setAssistantProject(null)}
                  />
                )}
                {tab === "board" ? (
                  <Board {...viewProps} selectedId={selection?.task?.id} />
                ) : tab === "list" ? (
                  <TaskList {...viewProps} />
                ) : (
                  <Calendar tasks={all} w={w} open={open} />
                )}
              </>
            )}
            {page === "calendar" && (
              <Calendar tasks={w.tasks} w={w} open={open} />
            )}
            {page === "teams" && <Teams w={w} />}
            {page === "notifications" && (
              <div className="content-box">
                <Notifications w={w} open={open} />
              </div>
            )}
            {page === "day" && (
              <>
                <p className="subline">
                  {new Date(w.today + "T12:00:00").toLocaleDateString("ru", {
                    day: "numeric",
                    month: "long",
                    weekday: "long",
                  })}
                </p>
                <h3>Сегодня и просроченные</h3>
                <TaskList
                  {...viewProps}
                  members={w.members}
                  tasks={w.tasks.filter(
                    (t) =>
                      t.assignee_id === w.me.id &&
                      t.status !== "done" &&
                      t.due &&
                      t.due <= w.today,
                  )}
                />
                <h3>Остальные мои задачи</h3>
                <TaskList
                  {...viewProps}
                  members={w.members}
                  tasks={w.tasks.filter(
                    (t) =>
                      t.assignee_id === w.me.id &&
                      t.status !== "done" &&
                      (!t.due || t.due > w.today),
                  )}
                />
              </>
            )}
            {page === "analytics" && <Analytics workspace={w} open={open} />}
          </section>
          {selection && editorTeam ? (
            <TaskEditor
              key={
                selection.task?.id ??
                "new-" + selection.projectId + "-" + selection.status
              }
              selection={selection}
              members={w.members.filter((m) => m.team_id === editorTeam)}
              close={() => setSelection(null)}
            />
          ) : (
            isProject && project && (
              <Overview w={w} tasks={all} members={members} open={open} />
            )
          )}
        </div>
      </main>
      {deleteTarget && (
        <DeleteProjectDialog
          project={deleteTarget}
          close={() => setDeleteTarget(null)}
          onDeleted={() => {
            setDeleteTarget(null);
            setAssistantProject(null);
            go("/projects", true);
          }}
        />
      )}
      {showProject && (
        <div className="overlay">
          <section className="modal" role="dialog" aria-label="Новый проект">
            <div className="detail-top">
              <h2>Новый проект</h2>
              <button
                className="icon-btn"
                onClick={() => setShowProject(false)}
                aria-label="Закрыть"
              >
                <X />
              </button>
            </div>
            <form
              className="editor"
              onSubmit={(e) => {
                e.preventDefault();
                projectWrite.mutate({
                  path: `/teams/${teamId || owned[0].team_id}/projects`,
                  data: { name: newName },
                });
              }}
            >
              <label>
                Название
                <input
                  required
                  maxLength={120}
                  autoFocus
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                />
              </label>
              <label>
                Команда
                <select
                  value={teamId || owned[0]?.team_id}
                  onChange={(e) => setTeamId(e.target.value)}
                >
                  {owned.map((m) => (
                    <option key={m.team_id} value={m.team_id}>
                      {w.teams.find((t) => t.id === m.team_id)?.name}
                    </option>
                  ))}
                </select>
              </label>
              <ErrorLine error={projectWrite.error} />
              <Button disabled={projectWrite.isPending}>Создать проект</Button>
            </form>
          </section>
        </div>
      )}
    </div>
  );
}
