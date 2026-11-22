import { useState } from "react";
import { CalendarDays, Columns3, Bell, Sprout } from "lucide-react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../shared/api";
import { Brand, Button, ErrorLine } from "../shared/UI";

export function Auth() {
  const [mode, setMode] = useState<"login" | "register">("login");
  const cache = useQueryClient();
  const write = useMutation({
    mutationFn: ({ path, data }: { path: string; data?: unknown }) =>
      api("/auth/" + path, "POST", data),
    onSuccess: async () => {
      await cache.invalidateQueries({ queryKey: ["workspace"] });
    },
  });
  return (
    <main className="auth">
      <section className="auth-art">
        <Brand />
        <div className="auth-copy">
          <Sprout size={50} />
          <h1>
            Работаем
            <br />
            <em>вместе.</em>
          </h1>
          <div className="auth-features">
            <span>
              <Columns3 />
              Kanban-доски
            </span>
            <span>
              <CalendarDays />
              Календарь
            </span>
            <span>
              <Bell />
              Уведомления
            </span>
          </div>
        </div>
      </section>
      <section className="signin">
        <div>
          <span className="eyebrow">Рабочее пространство</span>
          <h2>{mode === "login" ? "Вход в PlanT" : "Создать аккаунт"}</h2>
          <form
            key={mode}
            className="editor"
            onSubmit={(e) => {
              e.preventDefault();
              write.mutate({
                path: mode,
                data: Object.fromEntries(new FormData(e.currentTarget)),
              });
            }}
          >
            {mode === "register" && (
              <label>
                Имя
                <input
                  name="name"
                  autoComplete="name"
                  maxLength={120}
                  required
                />
              </label>
            )}
            <label>
              Электронная почта
              <input
                name="email"
                type="email"
                placeholder="name@example.org"
                required
                autoComplete="email"
              />
            </label>
            <label>
              Пароль
              <input
                type="password"
                name="password"
                minLength={8}
                maxLength={128}
                autoComplete={
                  mode === "login" ? "current-password" : "new-password"
                }
                required
                placeholder={mode === "register" ? "Минимум 8 символов" : ""}
              />
            </label>
            <Button disabled={write.isPending}>
              {mode === "login" ? "Войти" : "Создать аккаунт"}
            </Button>
          </form>
          <ErrorLine error={write.error} />
          <button
            className="text-btn"
            onClick={() => {
              write.reset();
              setMode(mode === "login" ? "register" : "login");
            }}
          >
            {mode === "login"
              ? "Зарегистрироваться"
              : "Уже есть аккаунт? Войти"}
          </button>
          <div className="demo-link">
            <Button
              variant="outline"
              disabled={write.isPending}
              onClick={() => write.mutate({ path: "demo" })}
            >
              <Columns3 size={17} />
              Открыть демодоску
            </Button>
            <small>Отдельный проект с примерами задач</small>
          </div>
        </div>
      </section>
    </main>
  );
}
