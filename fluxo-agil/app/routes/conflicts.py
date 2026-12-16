from typing import Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Task
from app.serializers import task_read

router = APIRouter(tags=["conflicts"])

ACTIVE_STATUSES = ("doing", "review")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def find_conflicts(db: Session) -> List[Dict]:
    active = (
        db.execute(
            select(Task).where(Task.status.in_(ACTIVE_STATUSES)).order_by(Task.id)
        )
        .scalars()
        .all()
    )
    conflicts: List[Dict] = []
    for i in range(len(active)):
        for j in range(i + 1, len(active)):
            a, b = active[i], active[j]
            b_names = {imp.impact_name.lower() for imp in b.impacts}
            shared = []
            for imp in a.impacts:
                if imp.impact_name.lower() in b_names and imp.impact_name not in shared:
                    shared.append(imp.impact_name)
            if shared:
                conflicts.append(
                    {"a": task_read(a), "b": task_read(b), "shared": shared}
                )
    return conflicts


@router.get("/api/conflicts")
def list_conflicts(db: Session = Depends(get_db)):
    return find_conflicts(db)
