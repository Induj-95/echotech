from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.database import get_db
from app.models.user import User
from app.seed.demo_dataset import seed_demo_organization

router = APIRouter(prefix="/demo", tags=["Demonstration Dataset"])


@router.post("/seed")
def seed_demo_data(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    summary = seed_demo_organization(db)
    return {"status": "seeded", **summary}
