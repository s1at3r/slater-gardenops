"""Harvest records and season reports: yield and revenue per crop and per bed-foot."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.models import Bed, Crop, HarvestRecord, Planting
from app.schemas import HarvestCropSummary, HarvestIn, HarvestOut, HarvestSummaryOut

router = APIRouter(prefix="/api/harvests", tags=["harvests"])


def _out(h: HarvestRecord) -> HarvestOut:
    out = HarvestOut.model_validate(h)
    out.crop_name = h.crop.name + (f" ({h.crop.variety})" if h.crop.variety else "")
    out.bed_name = h.bed.name if h.bed else None
    if h.price_per_unit is not None:
        out.revenue = round(h.quantity * h.price_per_unit, 2)
    return out


def _season_range(season: int) -> tuple[date, date]:
    return date(season, 1, 1), date(season, 12, 31)


@router.get("", response_model=list[HarvestOut])
def list_harvests(
    season: int | None = None,
    crop_id: int | None = None,
    planting_id: int | None = None,
    db: Session = Depends(get_db),
):
    stmt = select(HarvestRecord).options(
        selectinload(HarvestRecord.crop), selectinload(HarvestRecord.bed)
    )
    if season is not None:
        start, end = _season_range(season)
        stmt = stmt.where(HarvestRecord.harvested_on.between(start, end))
    if crop_id is not None:
        stmt = stmt.where(HarvestRecord.crop_id == crop_id)
    if planting_id is not None:
        stmt = stmt.where(HarvestRecord.planting_id == planting_id)
    stmt = stmt.order_by(HarvestRecord.harvested_on.desc(), HarvestRecord.id.desc())
    return [_out(h) for h in db.scalars(stmt)]


@router.post("", response_model=HarvestOut, status_code=status.HTTP_201_CREATED)
def log_harvest(body: HarvestIn, db: Session = Depends(get_db)):
    data = body.model_dump()
    if body.planting_id is not None:
        planting = db.get(Planting, body.planting_id)
        if planting is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Planting not found")
        data["crop_id"] = data["crop_id"] or planting.crop_id
        data["bed_id"] = data["bed_id"] or planting.bed_id
        if planting.status in ("planned", "started", "sown", "transplanted", "growing"):
            planting.status = "harvesting"
    if data["crop_id"] is None or db.get(Crop, data["crop_id"]) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Choose a crop or a planting")
    if data["bed_id"] is not None and db.get(Bed, data["bed_id"]) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Bed not found")
    data["harvested_on"] = data["harvested_on"] or date.today()
    record = HarvestRecord(**data)
    db.add(record)
    db.commit()
    db.refresh(record)
    return _out(record)


@router.delete("/{harvest_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_harvest(harvest_id: int, db: Session = Depends(get_db)):
    record = db.get(HarvestRecord, harvest_id)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Harvest not found")
    db.delete(record)
    db.commit()


@router.get("/summary", response_model=HarvestSummaryOut)
def season_summary(season: int | None = None, db: Session = Depends(get_db)):
    """Totals per crop for a season, with revenue and yield per bed-foot planted."""
    season = season or date.today().year
    start, end = _season_range(season)
    records = list(
        db.scalars(
            select(HarvestRecord)
            .where(HarvestRecord.harvested_on.between(start, end))
            .options(selectinload(HarvestRecord.crop))
        )
    )
    # Bed-feet planted per crop this season (for per-bed-foot figures).
    bed_feet: dict[int, float] = {}
    for p in db.scalars(select(Planting).where(Planting.season == season)):
        if p.bed_feet and p.status != "failed":
            bed_feet[p.crop_id] = bed_feet.get(p.crop_id, 0.0) + p.bed_feet

    by_crop: dict[int, dict] = {}
    by_destination: dict[str, float] = {}
    for h in records:
        row = by_crop.setdefault(
            h.crop_id,
            {"crop": h.crop.name + (f" ({h.crop.variety})" if h.crop.variety else ""),
             "totals": {}, "revenue": 0.0, "harvests": 0, "cull": 0.0, "all": 0.0},
        )
        row["totals"][h.unit] = row["totals"].get(h.unit, 0.0) + h.quantity
        row["harvests"] += 1
        row["all"] += h.quantity
        if h.grade == "cull":
            row["cull"] += h.quantity
        revenue = h.quantity * h.price_per_unit if h.price_per_unit is not None else 0.0
        row["revenue"] += revenue
        dest = h.destination or "unspecified"
        by_destination[dest] = round(by_destination.get(dest, 0.0) + revenue, 2)

    crops = []
    for crop_id, row in by_crop.items():
        feet = round(bed_feet.get(crop_id, 0.0), 1)
        crops.append(
            HarvestCropSummary(
                crop_id=crop_id,
                crop=row["crop"],
                totals={u: round(q, 2) for u, q in row["totals"].items()},
                revenue=round(row["revenue"], 2),
                bed_feet=feet,
                revenue_per_bed_foot=round(row["revenue"] / feet, 2) if feet else None,
                yield_per_bed_foot=(
                    {u: round(q / feet, 3) for u, q in row["totals"].items()} if feet else {}
                ),
                harvests=row["harvests"],
                cull_pct=round(row["cull"] / row["all"] * 100, 1) if row["all"] else None,
            )
        )
    crops.sort(key=lambda c: c.revenue, reverse=True)
    return HarvestSummaryOut(
        season=season,
        revenue=round(sum(c.revenue for c in crops), 2),
        harvests=len(records),
        by_crop=crops,
        by_destination=by_destination,
    )
