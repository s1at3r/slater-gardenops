from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import ProfileIn, ProfileOut
from app.seed import get_profile

router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("", response_model=ProfileOut)
def read_profile(db: Session = Depends(get_db)):
    return get_profile(db)


@router.put("", response_model=ProfileOut)
def update_profile(body: ProfileIn, db: Session = Depends(get_db)):
    profile = get_profile(db)
    for field, value in body.model_dump().items():
        setattr(profile, field, value)
    db.commit()
    return profile
