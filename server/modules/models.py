from datetime import date, datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Index, JSON, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str | None]
    demo: Mapped[bool] = mapped_column(default=False)
    color: Mapped[str] = mapped_column(default="sage")


class Login(Base):
    __tablename__ = "sessions"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expires: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Team(Base):
    __tablename__ = "teams"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]


class Member(Base):
    __tablename__ = "members"
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    role: Mapped[str]


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), index=True)
    name: Mapped[str]
    color: Mapped[str] = mapped_column(default="sage")


class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    title: Mapped[str]
    description: Mapped[str] = mapped_column(default="")
    status: Mapped[str] = mapped_column(default="planned")
    priority: Mapped[str] = mapped_column(default="medium")
    assignee_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    creator_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    due: Mapped[date | None]
    position: Mapped[int] = mapped_column(default=0)
    version: Mapped[int] = mapped_column(default=1)
    checklist: Mapped[list] = mapped_column(JSON, default=list)
    __table_args__ = (Index("ix_board", "project_id", "status", "position"), Index("ix_due", "due"))


def task_snapshot(task: Task) -> dict:
    return {
        "status": task.status,
        "due": task.due.isoformat() if task.due else None,
        "assignee_id": task.assignee_id,
    }


class Activity(Base):
    __tablename__ = "activities"
    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str]
    body: Mapped[str]
    task_change: Mapped[dict | None] = mapped_column(JSON(none_as_null=True), nullable=True)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AssistantSettings(Base):
    __tablename__ = "assistant_settings"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    endpoint: Mapped[str]
    model: Mapped[str]
    encrypted_key: Mapped[str]


class AssistantProposal(Base):
    __tablename__ = "assistant_proposals"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    expires: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    action: Mapped[dict] = mapped_column(JSON)
    result_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"))


class RiskSample(Base):
    __tablename__ = "risk_samples"
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True)
    due: Mapped[date] = mapped_column(primary_key=True)
    captured: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    features: Mapped[list[float]] = mapped_column(JSON)
    late: Mapped[bool | None]


class RiskModel(Base):
    __tablename__ = "risk_models"
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True
    )
    samples: Mapped[int]
    weights: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    evaluation: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))


class Notice(Base):
    __tablename__ = "notices"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"))
    body: Mapped[str]
    kind: Mapped[str]
    dedupe: Mapped[str] = mapped_column(unique=True)
    is_read: Mapped[bool] = mapped_column(default=False)
    email_state: Mapped[str] = mapped_column(default="pending")
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class GoogleAccount(Base):
    __tablename__ = "google_accounts"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    refresh_token: Mapped[str]
    status: Mapped[str] = mapped_column(default="pending")


class OAuthState(Base):
    __tablename__ = "oauth_states"
    key: Mapped[str] = mapped_column(primary_key=True)
    session_key: Mapped[str] = mapped_column(ForeignKey("sessions.key", ondelete="CASCADE"))
    expires: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CalendarEvent(Base):
    __tablename__ = "calendar_events"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    # Keep the external ID after task deletion so the next sync can remove the event.
    task_id: Mapped[int] = mapped_column(primary_key=True)
    external_id: Mapped[str]
    fingerprint: Mapped[str]
    __table_args__ = (UniqueConstraint("user_id", "external_id"),)
