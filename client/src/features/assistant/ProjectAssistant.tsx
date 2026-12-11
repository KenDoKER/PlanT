import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Send, Settings2, X } from "lucide-react";
import { api, useWrite } from "../../shared/api";
import { Button, ErrorLine } from "../../shared/UI";
import type { Task } from "../../shared/model";
import "./assistant.css";

type Settings = { configured: boolean; endpoint: string; model: string };
type Proposal = {
  id: number;
  task_id: number | null;
  title: string;
  changes: Record<string, string>;
};
type ChatLine = {
  role: "user" | "assistant";
  content: string;
  taskId?: number;
};
type ChatReply = { message: string; proposal?: Proposal };

function ConnectionForm({
  settings,
  stayOpen,
}: {
  settings: Settings;
  stayOpen: () => void;
}) {
  const cache = useQueryClient();
  const [endpoint, setEndpoint] = useState(
    settings.endpoint || "https://api.openai.com/v1",
  );
  const [model, setModel] = useState(settings.model);
  const [key, setKey] = useState("");
  const [notice, setNotice] = useState("");
  const write = useMutation({
    mutationFn: (operation: "save" | "test" | "disconnect") => {
      setNotice("");
      if (operation === "save") {
        return api("/assistant/settings", "PUT", {
          endpoint: endpoint.trim(),
          model: model.trim(),
          api_key: key.trim() || null,
        });
      }
      return api("/assistant/" + operation, "POST");
    },
    onSuccess: async (_, operation) => {
      if (operation === "save") stayOpen();
      setKey("");
      setNotice(
        {
          save: "Настройки сохранены.",
          test: "Подключение и вызов инструментов проверены.",
          disconnect: "Ключ удалён.",
        }[operation],
      );
      await cache.invalidateQueries({ queryKey: ["assistant-settings"] });
      if (operation === "save") {
        const saved = cache.getQueryData<Settings>(["assistant-settings"]);
        if (saved?.configured) {
          setEndpoint(saved.endpoint);
          setModel(saved.model);
        }
      }
    },
  });
  const changed =
    endpoint.trim() !== settings.endpoint ||
    model.trim() !== settings.model ||
    !!key;
  return (
    <form
      className="editor assistant-settings"
      onSubmit={(event) => {
        event.preventDefault();
        write.mutate("save");
      }}
    >
      <label>
        Адрес API
        <input
          type="url"
          required
          maxLength={400}
          value={endpoint}
          onChange={(event) => setEndpoint(event.target.value)}
        />
      </label>
      <label>
        Модель
        <input
          required
          maxLength={128}
          value={model}
          placeholder="Идентификатор модели у провайдера"
          onChange={(event) => setModel(event.target.value)}
        />
      </label>
      <label>
        API-ключ
        <input
          type="password"
          autoComplete="new-password"
          maxLength={4096}
          required={
            !settings.configured || endpoint.trim() !== settings.endpoint
          }
          placeholder={
            settings.configured
              ? "Введите, чтобы заменить ключ"
              : "Введите ключ провайдера"
          }
          value={key}
          onChange={(event) => setKey(event.target.value)}
        />
      </label>
      <p className="analytics-note">
        Публичный HTTPS API с поддержкой Chat Completions и вызова инструментов.
      </p>
      <div className="project-actions">
        <Button type="submit" disabled={write.isPending || !changed}>
          Сохранить
        </Button>
        <Button
          type="button"
          variant="outline"
          disabled={write.isPending || !settings.configured || changed}
          onClick={() => write.mutate("test")}
        >
          Проверить подключение
        </Button>
        {settings.configured && (
          <Button
            type="button"
            variant="ghost"
            disabled={write.isPending}
            onClick={() => write.mutate("disconnect")}
          >
            Отключить
          </Button>
        )}
      </div>
      <ErrorLine error={write.error} />
      {notice && <p role="status">{notice}</p>}
    </form>
  );
}

export function ProjectAssistant({
  projectId,
  tasks,
  open,
  close,
}: {
  projectId: number;
  tasks: Task[];
  open: (task: Task) => void;
  close: () => void;
}) {
  const settings = useQuery({
    queryKey: ["assistant-settings"],
    queryFn: () => api<Settings>("/assistant/settings"),
  });
  const [config, setConfig] = useState(false);
  const [messages, setMessages] = useState<ChatLine[]>([]);
  const [prompt, setPrompt] = useState("");
  const [proposal, setProposal] = useState<Proposal>();
  const path = `/projects/${projectId}/assistant`;
  const chat = useMutation({
    mutationFn: (message: string) =>
      api<ChatReply>(path + "/chat", "POST", {
        message,
        history: messages
          .slice(-8)
          .map(({ role, content }) => ({ role, content })),
      }),
    onSuccess: (reply, message) => {
      setPrompt("");
      setProposal(reply.proposal);
      setMessages((lines) => [
        ...lines,
        { role: "user", content: message },
        { role: "assistant", content: reply.message },
      ]);
    },
  });
  const apply = useWrite(({ id }) => {
    if (!id) {
      setProposal(undefined);
      return;
    }
    const changes = proposal
      ? Object.entries(proposal.changes)
          .map(([field, value]) => `${field}: ${value}`)
          .join(", ")
      : "";
    setMessages((lines) => [
      ...lines,
      {
        role: "assistant",
        content: `Сохранено в PL-${id}. ${proposal?.title ?? ""} ${changes}`,
        taskId: id,
      },
    ]);
    setProposal(undefined);
  });
  const pending = chat.isPending || apply.isPending;
  return (
    <section
      className="content-box assistant-panel"
      aria-label="ИИ-ассистент проекта"
    >
      <div className="detail-top">
        <h2>ИИ-ассистент проекта</h2>
        <div className="project-actions">
          {settings.data?.configured && (
            <button
              className="icon-btn"
              type="button"
              aria-label="Настройки подключения"
              aria-expanded={config}
              onClick={() => setConfig(!config)}
            >
              <Settings2 size={17} />
            </button>
          )}
          <button
            className="icon-btn"
            type="button"
            aria-label="Закрыть ассистента"
            onClick={close}
          >
            <X size={18} />
          </button>
        </div>
      </div>
      <ErrorLine error={settings.error} />
      {settings.isPending && <p role="status">Загружаем настройки…</p>}
      {settings.data && (config || !settings.data.configured) && (
        <ConnectionForm
          settings={settings.data}
          stayOpen={() => setConfig(true)}
        />
      )}
      {config && settings.data?.configured && (
        <Button
          type="button"
          variant="outline"
          className="assistant-back"
          onClick={() => setConfig(false)}
        >
          Открыть чат
        </Button>
      )}
      {settings.data?.configured && !config && (
        <>
          <p className="analytics-note">
            Запрос и сведения, найденные в этом проекте, передаются выбранному
            провайдеру.
          </p>
          {messages.length > 0 && (
            <div
              className="assistant-messages"
              role="log"
              aria-label="Переписка"
            >
              {messages.map((line, index) => {
                const task = tasks.find((item) => item.id === line.taskId);
                return (
                  <div key={index} className={line.role}>
                    <p>{line.content}</p>
                    {task && (
                      <Button
                        type="button"
                        variant="outline"
                        onClick={() => open(task)}
                      >
                        Открыть PL-{task.id}
                      </Button>
                    )}
                  </div>
                );
              })}
            </div>
          )}
          {proposal && (
            <div className="assistant-proposal">
              <h3>
                {proposal.task_id
                  ? `PL-${proposal.task_id} · ${proposal.title}`
                  : `Создать задачу «${proposal.title}»`}
              </h3>
              <dl>
                {Object.entries(proposal.changes).map(([field, value]) => (
                  <div key={field}>
                    <dt>{field}</dt>
                    <dd>{value}</dd>
                  </div>
                ))}
              </dl>
              <div className="project-actions">
                <Button
                  type="button"
                  disabled={pending}
                  onClick={() =>
                    apply.mutate({
                      path: `${path}/proposals/${proposal.id}/apply`,
                    })
                  }
                >
                  Применить
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  disabled={pending}
                  onClick={() =>
                    apply.mutate({
                      path: `${path}/proposals/${proposal.id}/discard`,
                    })
                  }
                >
                  Отменить
                </Button>
              </div>
              <ErrorLine error={apply.error} />
            </div>
          )}
          <form
            className="editor"
            onSubmit={(event) => {
              event.preventDefault();
              if (!prompt.trim() || pending) return;
              setProposal(undefined);
              apply.reset();
              chat.mutate(prompt.trim());
            }}
          >
            <label>
              Запрос ассистенту
              <textarea
                value={prompt}
                maxLength={2000}
                placeholder="Найди задачу по авторизации"
                onChange={(event) => setPrompt(event.target.value)}
              />
            </label>
            <Button type="submit" disabled={pending || !prompt.trim()}>
              <Send size={15} />
              {chat.isPending ? "Ждём ответ…" : "Отправить"}
            </Button>
            <ErrorLine error={chat.error} />
          </form>
        </>
      )}
    </section>
  );
}
