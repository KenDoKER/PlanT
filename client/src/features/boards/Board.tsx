import {
  DndContext,
  KeyboardSensor,
  PointerSensor,
  closestCorners,
  useDroppable,
  useSensor,
  useSensors,
  type DragEndEvent,
} from "@dnd-kit/core";
import {
  SortableContext,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import {
  CalendarDays,
  CheckCheck,
  CircleCheck,
  GripVertical,
  ListChecks,
  MessageSquare,
  Plus,
} from "lucide-react";
import { Avatar, ErrorLine } from "../../shared/UI";
import {
  overdue,
  priorities,
  shortDate,
  stageKeys,
  stages,
  type Member,
  type Task,
  type Status,
} from "../../shared/model";
import { useWrite } from "../../shared/api";

interface Props {
  selectedId?: number;
  tasks: Task[];
  members: Member[];
  today: string;
  open: (task: Task) => void;
  create: (status: Status) => void;
}
function TaskCard({
  task,
  selectedId,
  members,
  today,
  open,
}: { task: Task } & Pick<Props, "members" | "today" | "open" | "selectedId">) {
  const drag = useSortable({ id: task.id, data: { status: task.status } });
  const done = task.checklist.filter((c) => c.done).length;
  return (
    <article
      ref={drag.setNodeRef}
      data-selected={task.id === selectedId || undefined}
      className={`task-card ${task.status} ${drag.isDragging ? "dragging" : ""}`}
      style={{
        transform: CSS.Transform.toString(drag.transform),
        transition: drag.transition,
      }}
    >
      <div className="card-top">
        <span className="task-key">PL-{task.id}</span>
        <span className={`priority ${task.priority}`}>
          {priorities[task.priority]}
        </span>
      </div>
      <button className="card-title" onClick={() => open(task)}>
        {task.title}
      </button>
      <div className="card-bottom">
        <Avatar small person={members.find((m) => m.id === task.assignee_id)} />
        {task.due && (
          <span
            className={overdue(task, today) ? "late" : ""}
            title={overdue(task, today) ? "Просрочено" : "Срок"}
          >
            <CalendarDays />
            {shortDate(task.due)}
          </span>
        )}
      </div>
      <div className="card-foot">
        <div>
          {task.checklist.length > 0 && (
            <span data-complete={done === task.checklist.length || undefined}>
              <ListChecks />
              {done}/{task.checklist.length}
            </span>
          )}
          {task.comments > 0 && (
            <span>
              <MessageSquare />
              {task.comments}
            </span>
          )}
          {task.status === "done" && <CheckCheck className="complete" />}
        </div>
        <button
          className="handle"
          ref={drag.setActivatorNodeRef}
          {...drag.attributes}
          {...drag.listeners}
          aria-label={"Переместить " + task.title}
        >
          <GripVertical size={17} />
        </button>
      </div>
    </article>
  );
}
function Column({ status, ...props }: Props & { status: Status }) {
  const drop = useDroppable({ id: status, data: { status } });
  return (
    <section
      ref={drop.setNodeRef}
      className={`lane ${status} ${drop.isOver ? "over" : ""}`}
      aria-label={stages[status]}
    >
      <div className="lane-head">
        <i />
        {stages[status]}
        <span>{props.tasks.length}</span>
      </div>
      <SortableContext
        items={props.tasks.map((t) => t.id)}
        strategy={verticalListSortingStrategy}
      >
        {props.tasks.map((task) => (
          <TaskCard key={task.id} task={task} {...props} />
        ))}
      </SortableContext>
      <button className="add-card" onClick={() => props.create(status)}>
        <Plus size={15} />
        Добавить задачу
      </button>
    </section>
  );
}
export function Board(props: Props) {
  const write = useWrite();
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 5 } }),
    useSensor(KeyboardSensor, {
      coordinateGetter: sortableKeyboardCoordinates,
    }),
  );
  function end({ active, over }: DragEndEvent) {
    if (!over || active.id === over.id || write.isPending) return;
    const task = props.tasks.find((t) => t.id === active.id);
    if (!task) return;
    const status = over.data.current?.status as Status;
    let before = typeof over.id === "number" ? over.id : null;
    if (before && task.status === status) {
      const column = props.tasks.filter((t) => t.status === status);
      const destination = column.findIndex((t) => t.id === before);
      if (column.indexOf(task) < destination)
        before = column[destination + 1]?.id ?? null;
    }
    write.mutate({
      path: `/tasks/${task.id}/move`,
      data: { status, version: task.version, before_id: before },
    });
  }
  return (
    <>
      <ErrorLine error={write.error} />
      <DndContext
        sensors={sensors}
        collisionDetection={closestCorners}
        onDragEnd={end}
      >
        <div className="board">
          {stageKeys.map((status) => (
            <Column
              key={status}
              {...props}
              status={status}
              tasks={props.tasks.filter((t) => t.status === status)}
            />
          ))}
        </div>
      </DndContext>
    </>
  );
}
export function TaskList({
  tasks,
  open,
  today,
  members,
}: Omit<Props, "create">) {
  if (!tasks.length)
    return (
      <div className="empty">
        <CircleCheck /> Задач пока нет
      </div>
    );
  return (
    <div className="task-list">
      {tasks.map((t) => (
        <button key={t.id} onClick={() => open(t)}>
          <span className="task-key">PL-{t.id}</span>
          <strong>{t.title}</strong>
          <span className={`stage-text ${t.status}`}>{stages[t.status]}</span>
          <span className={overdue(t, today) ? "late" : ""}>
            {t.due ? shortDate(t.due) : "Без срока"}
          </span>
          <Avatar small person={members.find((m) => m.id === t.assignee_id)} />
        </button>
      ))}
    </div>
  );
}
