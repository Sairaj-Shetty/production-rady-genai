import logging
import uuid
from fastapi import FastAPI, Depends, HTTPException, Query, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, func, text
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.security import hash_password, verify_password, create_token, decode_token
from app.db.database import Base, engine, get_db
from app.models.models import (
    User,
    Ticket,
    Comment,
    StatusHistory,
    Conversation,
    Suggestion,
)
from app.schemas.schemas import (
    UserCreate,
    UserOut,
    Login,
    TicketCreate,
    TicketUpdate,
    TicketOut,
    CommentCreate,
    AssistantRequest,
)
from app.services.assistant import answer, retrieve

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s"
)
log = logging.getLogger("rady")
app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    docs_url=None if settings.production else "/docs",
    redoc_url=None if settings.production else "/redoc",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[x.strip() for x in settings.cors_origins.split(",")],
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Authorization", "Content-Type"],
)
security = HTTPBearer(auto_error=False)


@app.middleware("http")
async def request_log(request: Request, call_next):
    rid = request.headers.get("x-request-id", str(uuid.uuid4()))
    response = await call_next(request)
    response.headers["X-Request-ID"] = rid
    log.info(
        "request_id=%s method=%s path=%s status=%s",
        rid,
        request.method,
        request.url.path,
        response.status_code,
    )
    return response


@app.on_event("startup")
def startup():
    # Convenience for local/demo deployments; production deployments should run Alembic first.
    Base.metadata.create_all(bind=engine)


@app.get("/health/live")
def live():
    return {"status": "ok"}


@app.get("/health/ready")
def ready(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ready", "database": "ok"}
    except Exception as e:
        raise HTTPException(503, "Database unavailable") from e


def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(security),
    db: Session = Depends(get_db),
):
    if not creds:
        raise HTTPException(
            401, "Authentication required", headers={"WWW-Authenticate": "Bearer"}
        )
    try:
        data = decode_token(creds.credentials)
    except ValueError as e:
        raise HTTPException(401, str(e)) from e
    user = db.get(User, data["sub"])
    if not user or not user.is_active:
        raise HTTPException(401, "Inactive or unknown user")
    return user


def admin(user: User = Depends(current_user)):
    if user.role != "admin":
        raise HTTPException(403, "Administrator role required")
    return user


@app.post("/auth/register", response_model=UserOut, status_code=201)
def register(payload: UserCreate, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == payload.email.lower())):
        raise HTTPException(409, "Email already registered")
    user = User(
        email=payload.email.lower(),
        name=payload.name,
        password_hash=hash_password(payload.password),
        role="user",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.post("/auth/login")
def login(payload: Login, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    return {
        "access_token": create_token(user.id, user.role),
        "token_type": "bearer",
        "user": UserOut.model_validate(user),
    }


@app.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@app.post("/tickets", response_model=TicketOut, status_code=201)
def create_ticket(
    payload: TicketCreate,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    if payload.priority not in {"low", "medium", "high", "critical"}:
        raise HTTPException(422, "Invalid priority")
    ticket = Ticket(
        public_id="RAD-" + uuid.uuid4().hex[:8].upper(),
        title=payload.title,
        description=payload.description,
        category=payload.category.lower(),
        priority=payload.priority,
        owner_id=user.id,
    )
    db.add(ticket)
    db.flush()
    db.add(
        StatusHistory(
            ticket_id=ticket.id, actor_id=user.id, from_status=None, to_status="open"
        )
    )
    db.commit()
    db.refresh(ticket)
    return ticket


@app.get("/tickets")
def list_tickets(
    status: str | None = None,
    category: str | None = None,
    search: str | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Ticket)
    if user.role != "admin":
        stmt = stmt.where(Ticket.owner_id == user.id)
    if status:
        stmt = stmt.where(Ticket.status == status)
    if category:
        stmt = stmt.where(Ticket.category == category)
    if search:
        stmt = stmt.where(
            Ticket.title.ilike(f"%{search}%") | Ticket.description.ilike(f"%{search}%")
        )
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(
        stmt.order_by(Ticket.created_at.desc()).offset(offset).limit(limit)
    ).all()
    return {
        "items": [TicketOut.model_validate(x) for x in items],
        "total": total,
        "offset": offset,
        "limit": limit,
    }


def get_ticket(ticket_id: int, user: User, db: Session):
    ticket = db.get(Ticket, ticket_id)
    if not ticket:
        raise HTTPException(404, "Ticket not found")
    if user.role != "admin" and ticket.owner_id != user.id:
        raise HTTPException(403, "Not permitted to view this ticket")
    return ticket


@app.get("/tickets/{ticket_id}", response_model=TicketOut)
def ticket_detail(
    ticket_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    return get_ticket(ticket_id, user, db)


@app.patch("/tickets/{ticket_id}", response_model=TicketOut)
def update_ticket(
    ticket_id: int,
    payload: TicketUpdate,
    user: User = Depends(admin),
    db: Session = Depends(get_db),
):
    ticket = db.get(Ticket, ticket_id)
    if not ticket:
        raise HTTPException(404, "Ticket not found")
    values = payload.model_dump(exclude_unset=True)
    if "status" in values:
        if values["status"] not in {
            "open",
            "in_progress",
            "waiting",
            "resolved",
            "closed",
        }:
            raise HTTPException(422, "Invalid status")
        if values["status"] != ticket.status:
            db.add(
                StatusHistory(
                    ticket_id=ticket.id,
                    actor_id=user.id,
                    from_status=ticket.status,
                    to_status=values["status"],
                )
            )
    if "priority" in values and values["priority"] not in {
        "low",
        "medium",
        "high",
        "critical",
    }:
        raise HTTPException(422, "Invalid priority")
    for k, v in values.items():
        setattr(ticket, k, v)
    db.commit()
    db.refresh(ticket)
    return ticket


@app.post("/tickets/{ticket_id}/comments", status_code=201)
def add_comment(
    ticket_id: int,
    payload: CommentCreate,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    ticket = get_ticket(ticket_id, user, db)
    item = Comment(ticket_id=ticket.id, author_id=user.id, body=payload.body)
    db.add(item)
    db.commit()
    return {"id": item.id, "body": item.body, "created_at": item.created_at}


@app.get("/tickets/{ticket_id}/history")
def ticket_history(
    ticket_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    ticket = get_ticket(ticket_id, user, db)
    return [
        {
            "from": h.from_status,
            "to": h.to_status,
            "actor_id": h.actor_id,
            "created_at": h.created_at,
        }
        for h in db.scalars(
            select(StatusHistory)
            .where(StatusHistory.ticket_id == ticket.id)
            .order_by(StatusHistory.created_at)
        )
    ]


@app.post("/assistant")
def assistant(
    payload: AssistantRequest,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    try:
        result = answer(db, payload.question)
    except Exception as e:
        log.exception("Assistant provider failure")
        raise HTTPException(502, "AI provider request failed") from e
    db.add(
        Conversation(
            user_id=user.id, question=payload.question, answer=result["answer"]
        )
    )
    db.commit()
    return result


@app.get("/knowledge/search")
def knowledge_search(
    q: str = Query(min_length=2, max_length=300),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    return {"results": retrieve(db, q)}


@app.post("/tickets/{ticket_id}/suggestions")
def ticket_suggestion(
    ticket_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    ticket = get_ticket(ticket_id, user, db)
    result = answer(db, f"{ticket.title}: {ticket.description}")
    row = Suggestion(
        ticket_id=ticket.id,
        summary=ticket.description[:300],
        category=ticket.category,
        advice=result["answer"],
    )
    db.add(row)
    db.commit()
    return {
        **result,
        "ticket_id": ticket.public_id,
        "note": "Suggestion only; ticket status was not changed.",
    }


@app.get("/admin/summary")
def admin_summary(user: User = Depends(admin), db: Session = Depends(get_db)):
    return {
        "total": db.scalar(select(func.count(Ticket.id))),
        "by_status": dict(
            db.execute(
                select(Ticket.status, func.count()).group_by(Ticket.status)
            ).all()
        ),
    }
