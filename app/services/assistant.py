from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.models import KnowledgeDocument
from app.core.config import settings

SEED_DOCS = [
    (
        "Python Tutorial",
        "https://docs.python.org/3/tutorial/",
        "Python official docs",
        "The Python tutorial covers interpreter use, data structures, errors and exceptions, modules, virtual environments and packages.",
    ),
    (
        "Docker Get Started",
        "https://docs.docker.com/get-started/",
        "Docker official docs",
        "Docker documentation explains container images, containers, Dockerfiles, Compose, networking and persistent storage.",
    ),
    (
        "PostgreSQL Documentation",
        "https://www.postgresql.org/docs/current/",
        "PostgreSQL official docs",
        "PostgreSQL documentation covers SQL, indexes, transactions, authentication, backup and restore.",
    ),
    (
        "GitHub Actions Documentation",
        "https://docs.github.com/en/actions",
        "GitHub official docs",
        "GitHub Actions documentation covers workflows, jobs, runners, secrets, artifacts and deployment.",
    ),
]


def retrieve(db: Session, query: str, limit: int = 3):
    docs = list(db.scalars(select(KnowledgeDocument)))
    if not docs:
        return [
            {"title": t, "url": u, "source": s, "content": c}
            for t, u, s, c in SEED_DOCS
            if any(
                w in (t + c + query).lower()
                for w in query.lower().split()
                if len(w) > 3
            )
        ][:limit]
    terms = set(query.lower().split())
    scored = sorted(
        docs,
        key=lambda d: sum(1 for w in terms if w in (d.title + " " + d.content).lower()),
        reverse=True,
    )
    return [
        {"title": d.title, "url": d.url, "source": d.source, "content": d.content[:700]}
        for d in scored[:limit]
    ]


def answer(db: Session, question: str):
    docs = retrieve(db, question)
    if not settings.openai_api_key:
        return {
            "mode": "local-retrieval",
            "answer": "No LLM provider is configured. Here are official documentation references that may help; configure OPENAI_API_KEY for generated troubleshooting advice.",
            "sources": docs,
        }
    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key)
    context = "\n".join(f"{d['title']} ({d['url']}): {d['content']}" for d in docs)
    result = client.chat.completions.create(
        model=settings.llm_model,
        temperature=0.2,
        messages=[
            {
                "role": "system",
                "content": "You are a technical support assistant. Use only evidence in provided official documentation context. State uncertainty. Never claim to have changed or resolved anything. Include relevant source URLs.",
            },
            {
                "role": "user",
                "content": f"Question: {question}\n\nOfficial documentation context:\n{context}",
            },
        ],
    )
    return {
        "mode": "llm+retrieval",
        "answer": result.choices[0].message.content,
        "sources": docs,
    }
