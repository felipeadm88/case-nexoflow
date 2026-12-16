import uuid
from datetime import datetime

from sqlalchemy import select

from app.models import Project


def new_id() -> str:
    return uuid.uuid4().hex


def now() -> str:
    return datetime.now().isoformat()


def get_first_project(db):
    return db.execute(
        select(Project).order_by(Project.created_at).limit(1)
    ).scalars().first()
