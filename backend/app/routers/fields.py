"""Fields -> blocks -> beds, with bed-feet totals for market-garden planning."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.models import Bed, Block, Field
from app.routers.beds import bed_out
from app.schemas import BedOut, BlockIn, BlockOut, BulkBedsIn, FieldIn, FieldOut

router = APIRouter(prefix="/api", tags=["fields"])

INACTIVE = ("planned", "done", "failed")  # statuses that don't occupy bed space right now


def _in_use(bed: Bed) -> float:
    """Bed-feet currently occupied by plantings that are in the ground."""
    used = 0.0
    for p in bed.plantings:
        if p.status in INACTIVE:
            continue
        used += p.bed_feet or bed.length_ft or 0
    return min(used, bed.length_ft or used)


def _block_out(block: Block) -> BlockOut:
    out = BlockOut.model_validate(block)
    out.bed_count = len(block.beds)
    out.bed_feet = round(sum(b.length_ft or 0 for b in block.beds), 1)
    out.bed_feet_in_use = round(sum(_in_use(b) for b in block.beds), 1)
    return out


def _field_out(field: Field) -> FieldOut:
    blocks = [_block_out(b) for b in field.blocks]
    return FieldOut(
        id=field.id,
        name=field.name,
        area_acres=field.area_acres,
        notes=field.notes,
        blocks=blocks,
        bed_count=sum(b.bed_count for b in blocks),
        bed_feet=round(sum(b.bed_feet for b in blocks), 1),
        bed_feet_in_use=round(sum(b.bed_feet_in_use for b in blocks), 1),
    )


def _load_field(db: Session, field_id: int) -> Field:
    field = db.scalar(
        select(Field)
        .where(Field.id == field_id)
        .options(selectinload(Field.blocks).selectinload(Block.beds).selectinload(Bed.plantings))
    )
    if field is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Field not found")
    return field


def _get_block_or_404(db: Session, block_id: int) -> Block:
    block = db.get(Block, block_id)
    if block is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Block not found")
    return block


# ---------- Fields ----------
@router.get("/fields", response_model=list[FieldOut])
def list_fields(db: Session = Depends(get_db)):
    fields = db.scalars(
        select(Field)
        .order_by(Field.name)
        .options(selectinload(Field.blocks).selectinload(Block.beds).selectinload(Bed.plantings))
    ).all()
    return [_field_out(f) for f in fields]


@router.post("/fields", response_model=FieldOut, status_code=status.HTTP_201_CREATED)
def create_field(body: FieldIn, db: Session = Depends(get_db)):
    field = Field(**body.model_dump())
    db.add(field)
    db.commit()
    return _field_out(_load_field(db, field.id))


@router.put("/fields/{field_id}", response_model=FieldOut)
def update_field(field_id: int, body: FieldIn, db: Session = Depends(get_db)):
    field = _load_field(db, field_id)
    for k, v in body.model_dump().items():
        setattr(field, k, v)
    db.commit()
    return _field_out(field)


@router.delete("/fields/{field_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_field(field_id: int, db: Session = Depends(get_db)):
    field = _load_field(db, field_id)
    if field.blocks:
        raise HTTPException(status.HTTP_409_CONFLICT, "Delete or move this field's blocks first")
    db.delete(field)
    db.commit()


# ---------- Blocks ----------
@router.post(
    "/fields/{field_id}/blocks", response_model=BlockOut, status_code=status.HTTP_201_CREATED
)
def create_block(field_id: int, body: BlockIn, db: Session = Depends(get_db)):
    _load_field(db, field_id)
    block = Block(field_id=field_id, **body.model_dump())
    db.add(block)
    db.commit()
    db.refresh(block)
    return _block_out(block)


@router.put("/blocks/{block_id}", response_model=BlockOut)
def update_block(block_id: int, body: BlockIn, db: Session = Depends(get_db)):
    block = _get_block_or_404(db, block_id)
    for k, v in body.model_dump().items():
        setattr(block, k, v)
    db.commit()
    return _block_out(block)


@router.delete("/blocks/{block_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_block(block_id: int, db: Session = Depends(get_db)):
    block = _get_block_or_404(db, block_id)
    if block.beds:
        raise HTTPException(status.HTTP_409_CONFLICT, "Delete or move this block's beds first")
    db.delete(block)
    db.commit()


@router.post(
    "/blocks/{block_id}/beds/bulk",
    response_model=list[BedOut],
    status_code=status.HTTP_201_CREATED,
)
def create_beds_in_bulk(block_id: int, body: BulkBedsIn, db: Session = Depends(get_db)):
    """Lay out a run of identical beds in one go, numbered from `start_number`."""
    block = _get_block_or_404(db, block_id)
    prefix = body.prefix if body.prefix else f"{block.name}-"
    beds = [
        Bed(
            name=f"{prefix}{body.start_number + i}",
            block_id=block.id,
            kind=body.kind,
            length_ft=body.length_ft,
            width_ft=body.width_ft,
            irrigation=body.irrigation,
        )
        for i in range(body.count)
    ]
    db.add_all(beds)
    db.commit()
    return [bed_out(b) for b in beds]
