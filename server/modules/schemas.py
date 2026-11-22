from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
BodyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Status = Literal["planned", "active", "review", "done"]
Priority = Literal["low", "medium", "high"]
STATUS_NAMES = {
    "planned": "К выполнению",
    "active": "В работе",
    "review": "На проверке",
    "done": "Готово",
}


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Credentials(Input):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class Registration(Credentials):
    name: Name


class Named(Input):
    name: Name


class Invite(Input):
    email: EmailStr


class Check(Input):
    text: Name
    done: bool = False


class TaskFields(Input):
    title: Name
    status: Status = "planned"
    priority: Priority = "medium"
    due: date | None = Field(default=None, le=date(9999, 12, 30))
    assignee_id: int | None = Field(default=None, gt=0)
    description: str = Field(default="", max_length=6000)
    checklist: list[Check] = Field(default_factory=list, max_length=50)


class TaskUpdate(TaskFields):
    version: int = Field(ge=1)


class Move(Input):
    status: Status
    before_id: int | None = Field(default=None, gt=0)
    version: int = Field(ge=1)


class Comment(Input):
    body: BodyText
