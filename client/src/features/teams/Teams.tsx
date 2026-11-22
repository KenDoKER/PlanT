import { useState } from "react";
import { Users, Plus } from "lucide-react";
import { Avatar, Button, ErrorLine } from "../../shared/UI";
import { useWrite } from "../../shared/api";
import type { Team, Workspace } from "../../shared/model";

function TeamCard({ team, w }: { team: Team; w: Workspace }) {
  const [email, setEmail] = useState("");
  const write = useWrite(() => setEmail(""));
  const members = w.members.filter((m) => m.team_id === team.id);
  const owner = members.some((m) => m.id === w.me.id && m.role === "owner");
  return (
    <section className="content-box">
      <h2>
        <Users size={21} />
        {team.name}
      </h2>
      {members.map((m) => (
        <div className="member" key={m.id}>
          <Avatar person={m} />
          <div>
            <b>{m.name}</b>
            <small>{m.role === "owner" ? "Руководитель" : "Участник"}</small>
          </div>
        </div>
      ))}
      {owner && !w.me.demo && (
        <form
          className="inline-form"
          onSubmit={(e) => {
            e.preventDefault();
            write.mutate({
              path: `/teams/${team.id}/members`,
              data: { email },
            });
          }}
        >
          <label>
            Почта зарегистрированного участника
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
          <Button variant="outline" disabled={write.isPending}>
            Добавить
          </Button>
        </form>
      )}
      <ErrorLine error={write.error} />
    </section>
  );
}
export function Teams({ w }: { w: Workspace }) {
  const [name, setName] = useState("");
  const write = useWrite(() => setName(""));
  return (
    <div className="stack">
      <form
        className="inline-form content-box"
        onSubmit={(e) => {
          e.preventDefault();
          write.mutate({ path: "/teams", data: { name } });
        }}
      >
        <label>
          Новая команда
          <input
            placeholder="Название команды"
            required
            maxLength={120}
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </label>
        <Button disabled={write.isPending}>
          <Plus size={16} />
          Создать
        </Button>
      </form>
      <ErrorLine error={write.error} />
      {w.teams.map((t) => (
        <TeamCard key={t.id} team={t} w={w} />
      ))}
    </div>
  );
}
