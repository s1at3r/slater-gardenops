import re

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.models import Bed, Block
from app.schemas import BedIn, BedOut

router = APIRouter(prefix="/api/beds", tags=["beds"])


def natural_key(name: str) -> list:
    """Sort 'A-2' before 'A-10'."""
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", name)]


def bed_out(bed: Bed) -> BedOut:
    out = BedOut.model_validate(bed)
    if bed.length_ft and bed.width_ft:
        out.area_sqft = round(bed.length_ft * bed.width_ft, 1)
    if bed.block is not None:
        out.block_name = bed.block.name
        out.field_id = bed.block.field_id
        out.field_name = bed.block.field.name
    return out


def get_bed_or_404(db: Session, bed_id: int) -> Bed:
    bed = db.get(Bed, bed_id)
    if bed is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bed not found")
    return bed


def _check_block(db: Session, block_id: int | None) -> None:
    if block_id is not None and db.get(Block, block_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Block not found")


@router.get("", response_model=list[BedOut])
def list_beds(block_id: int | None = None, db: Session = Depends(get_db)):
    stmt = select(Bed).options(joinedload(Bed.block).joinedload(Block.field))
    if block_id is not None:
        stmt = stmt.where(Bed.block_id == block_id)
    beds = db.scalars(stmt).unique().all()
    beds = sorted(
        beds,
        key=lambda b: (
            b.block.field.name.lower() if b.block else "~",  # unassigned beds last
            natural_key(b.block.name) if b.block else [],
            natural_key(b.name),
        ),
    )
    return [bed_out(b) for b in beds]


@router.post("", response_model=BedOut, status_code=status.HTTP_201_CREATED)
def create_bed(body: BedIn, db: Session = Depends(get_db)):
    _check_block(db, body.block_id)
    bed = Bed(**body.model_dump())
    db.add(bed)
    db.commit()
    db.refresh(bed)
    return bed_out(bed)


@router.get("/{bed_id}", response_model=BedOut)
def read_bed(bed_id: int, db: Session = Depends(get_db)):
    return bed_out(get_bed_or_404(db, bed_id))


@router.put("/{bed_id}", response_model=BedOut)
def update_bed(bed_id: int, body: BedIn, db: Session = Depends(get_db)):
    bed = get_bed_or_404(db, bed_id)
    _check_block(db, body.block_id)
    for field, value in body.model_dump().items():
        setattr(bed, field, value)
    db.commit()
    db.refresh(bed)
    return bed_out(bed)


@router.delete("/{bed_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_bed(bed_id: int, db: Session = Depends(get_db)):
    bed = get_bed_or_404(db, bed_id)
    if bed.plantings:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Bed still has plantings; move or delete them first"
        )
    db.delete(bed)
    db.commit()
