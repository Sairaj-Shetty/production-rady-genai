from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=10, max_length=128)


class Login(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    name: str
    role: str


class TicketCreate(BaseModel):
    title: str = Field(min_length=4, max_length=180)
    description: str = Field(min_length=10, max_length=12000)
    category: str = "other"
    priority: str = "medium"


class TicketUpdate(BaseModel):
    status: str | None = None
    priority: str | None = None
    category: str | None = None
    assignee: str | None = None


class CommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=8000)


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    public_id: str
    title: str
    description: str
    category: str
    priority: str
    status: str
    assignee: str | None
    owner_id: int
    created_at: datetime
    updated_at: datetime


class AssistantRequest(BaseModel):
    question: str = Field(min_length=3, max_length=6000)
