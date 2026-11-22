"""Initial PostgreSQL schema. Kept independent of evolving application models."""

from alembic import op

revision = "0001"
down_revision = None


def upgrade():
    statements = [
        "CREATE TABLE users (id serial PRIMARY KEY, name varchar NOT NULL, email varchar NOT NULL UNIQUE, password_hash varchar, demo boolean NOT NULL, color varchar NOT NULL)",
        "CREATE TABLE sessions (key varchar(64) PRIMARY KEY, user_id integer NOT NULL REFERENCES users, expires timestamptz NOT NULL)",
        "CREATE TABLE teams (id serial PRIMARY KEY, name varchar NOT NULL)",
        "CREATE TABLE members (team_id integer REFERENCES teams, user_id integer REFERENCES users, role varchar NOT NULL CHECK (role IN ('owner','member')), PRIMARY KEY(team_id,user_id))",
        "CREATE TABLE projects (id serial PRIMARY KEY, team_id integer NOT NULL REFERENCES teams, name varchar NOT NULL, color varchar NOT NULL)",
        "CREATE INDEX ix_projects_team_id ON projects(team_id)",
        """CREATE TABLE tasks (id serial PRIMARY KEY, project_id integer NOT NULL REFERENCES projects,
            title varchar NOT NULL, description varchar NOT NULL, status varchar NOT NULL CHECK (status IN ('planned','active','review','done')),
            priority varchar NOT NULL CHECK (priority IN ('low','medium','high')), assignee_id integer REFERENCES users, creator_id integer NOT NULL REFERENCES users,
            due date, position integer NOT NULL, version integer NOT NULL, checklist json NOT NULL)""",
        "CREATE INDEX ix_board ON tasks(project_id,status,position)",
        "CREATE INDEX ix_due ON tasks(due)",
        "CREATE TABLE activities (id serial PRIMARY KEY, task_id integer NOT NULL REFERENCES tasks, author_id integer NOT NULL REFERENCES users, kind varchar NOT NULL, body varchar NOT NULL, created timestamptz NOT NULL)",
        "CREATE INDEX ix_activities_task_id ON activities(task_id)",
        """CREATE TABLE notices (id serial PRIMARY KEY, user_id integer NOT NULL REFERENCES users, task_id integer NOT NULL REFERENCES tasks, body varchar NOT NULL,
            kind varchar NOT NULL, dedupe varchar NOT NULL UNIQUE, is_read boolean NOT NULL, email_state varchar NOT NULL, created timestamptz NOT NULL)""",
        "CREATE INDEX ix_notices_user_id ON notices(user_id)",
        "CREATE TABLE google_accounts (user_id integer PRIMARY KEY REFERENCES users, refresh_token varchar NOT NULL, status varchar NOT NULL)",
        "CREATE TABLE oauth_states (key varchar PRIMARY KEY, session_key varchar(64) NOT NULL REFERENCES sessions(key) ON DELETE CASCADE, expires timestamptz NOT NULL)",
        "CREATE TABLE calendar_events (user_id integer REFERENCES users, task_id integer REFERENCES tasks, external_id varchar NOT NULL, fingerprint varchar NOT NULL, PRIMARY KEY(user_id,task_id), UNIQUE(user_id,external_id))",
    ]
    for statement in statements:
        op.execute(statement)


def downgrade():
    for table in (
        "calendar_events",
        "oauth_states",
        "google_accounts",
        "notices",
        "activities",
        "tasks",
        "projects",
        "members",
        "teams",
        "sessions",
        "users",
    ):
        op.drop_table(table)
