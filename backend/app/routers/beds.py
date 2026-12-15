from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Bed
from app.schemas import BedIn, BedOut

router = APIRouter(prefix="/api/beds", tags=["beds"])


def _out(bed: Bed) -> BedOut:
    out = BedOut.model_validate(bed)
    if bed.length_ft and bed.width_ft:
        out.area_sqft = round(bed.length_ft * bed.width_ft, 1)
    return out


def get_bed_or_404(db: Session, bed_id: int) -> Bed:
    bed = db.get(Bed, bed_id)
    if bed is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bed not found")
    return bed


@router.get("", response_model=list[BedOut])
def list_beds(db: Session = Depends(get_db)):
    return [_out(b) for b in db.scalars(select(Bed).order_by(Bed.name))]


@router.post("", response_model=BedOut, status_code=status.HTTP_201_CREATED)
def create_bed(body: BedIn, db: Session = Depends(get_db)):
    bed = Bed(**body.model_dump())
    db.add(bed)
    db.commit()
    db.refresh(bed)
    return _out(bed)


@router.get("/{bed_id}", response_model=BedOut)
def read_bed(bed_id: int, db: Session = Depends(get_db)):
    return _out(get_bed_or_404(db, bed_id))


@router.put("/{bed_id}", response_model=BedOut)
def update_bed(bed_id: int, body: BedIn, db: Session = Depends(get_db)):
    bed = get_bed_or_404(db, bed_id)
    for field, value in body.model_dump().items():
        setattr(bed, field, value)
    db.commit()
    return _out(bed)


@router.delete("/{bed_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_bed(bed_id: int, db: Session = Depends(get_db)):
    bed = get_bed_or_404(db, bed_id)
    if bed.plantings:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Bed still has plantings; move or delete them first"
        )
    db.delete(bed)
    db.commit()
