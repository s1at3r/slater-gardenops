from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.models import Bed, Crop, Planting
from app.routers.crops import get_crop_or_404
from app.schemas import PlantingIn, PlantingOut, PlantingUpdate, SuccessionIn
from app.seed import get_profile
from app.services.layout import plant_counts
from app.services.planner import CropTiming, frost_date_for_season, plan_dates, succession_dates

router = APIRouter(prefix="/api/plantings", tags=["plantings"])


def _out(p: Planting) -> PlantingOut:
    out = PlantingOut.model_validate(p)
    out.bed_name = p.bed.name if p.bed else None
    counts = plant_counts(
        bed_feet=p.bed_feet,
        rows=p.rows or p.crop.rows_per_bed,
        in_row_spacing_in=p.crop.spacing_in,
        sow_method=p.crop.sow_method,
        germination_pct=p.crop.germination_pct,
    )
    out.plants, out.seeds_or_cells = counts.plants, counts.seeds_or_cells
    return out


def _default_bed_feet(db: Session, planting: Planting) -> None:
    """A planting with a bed but no bed-feet takes the whole bed."""
    if planting.bed_feet is None and planting.bed_id is not None:
        bed = db.get(Bed, planting.bed_id)
        planting.bed_feet = bed.length_ft if bed else None


def _timing(crop: Crop) -> CropTiming:
    return CropTiming(
        sow_method=crop.sow_method,
        days_to_maturity=crop.days_to_maturity,
        start_indoors_weeks_before_frost=crop.start_indoors_weeks_before_frost,
        plant_out_weeks_from_frost=crop.plant_out_weeks_from_frost,
    )


def _check_bed(db: Session, bed_id: int | None) -> None:
    if bed_id is not None and db.get(Bed, bed_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Bed not found")


def _fill_dates(db: Session, planting: Planting, crop: Crop) -> None:
    """Fill any missing dates from crop timing and the garden's last frost date."""
    profile = get_profile(db)
    last_frost = (
        frost_date_for_season(profile.last_spring_frost, planting.season)
        if profile.last_spring_frost
        else None
    )
    if last_frost is None and planting.plant_out_date is None:
        return  # not enough info to plan
    planned = plan_dates(
        _timing(crop),
        last_frost or planting.plant_out_date,  # type: ignore[arg-type]
        plant_out=planting.plant_out_date,
    )
    planting.plant_out_date = planting.plant_out_date or planned.plant_out
    planting.start_indoors_date = planting.start_indoors_date or planned.start_indoors
    planting.expected_harvest_date = planting.expected_harvest_date or planned.expected_harvest


def _get_or_404(db: Session, planting_id: int) -> Planting:
    p = db.get(Planting, planting_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Planting not found")
    return p


@router.get("", response_model=list[PlantingOut])
def list_plantings(
    season: int | None = Query(default=None),
    bed_id: int | None = None,
    active_only: bool = False,
    db: Session = Depends(get_db),
):
    stmt = select(Planting).options(joinedload(Planting.crop), joinedload(Planting.bed))
    if season is not None:
        stmt = stmt.where(Planting.season == season)
    if bed_id is not None:
        stmt = stmt.where(Planting.bed_id == bed_id)
    if active_only:
        stmt = stmt.where(Planting.status.not_in(["done", "failed"]))
    stmt = stmt.order_by(Planting.plant_out_date.is_(None), Planting.plant_out_date)
    return [_out(p) for p in db.scalars(stmt).unique()]


@router.post("", response_model=PlantingOut, status_code=status.HTTP_201_CREATED)
def create_planting(body: PlantingIn, db: Session = Depends(get_db)):
    crop = get_crop_or_404(db, body.crop_id)
    _check_bed(db, body.bed_id)
    data = body.model_dump(exclude={"auto_schedule"})
    data["season"] = data["season"] or (body.plant_out_date or date.today()).year
    planting = Planting(**data)
    _default_bed_feet(db, planting)
    if body.auto_schedule:
        _fill_dates(db, planting, crop)
    db.add(planting)
    db.commit()
    db.refresh(planting)
    return _out(planting)


@router.post("/succession", response_model=list[PlantingOut], status_code=status.HTTP_201_CREATED)
def create_succession(body: SuccessionIn, db: Session = Depends(get_db)):
    """Create several plantings of one crop spaced out over time (e.g. lettuce every 14 days)."""
    crop = get_crop_or_404(db, body.crop_id)
    _check_bed(db, body.bed_id)
    created = []
    dates = succession_dates(body.first_plant_out, body.count, body.interval_days)
    for i, when in enumerate(dates):
        p = Planting(
            crop_id=crop.id,
            bed_id=body.bed_id,
            season=when.year,
            quantity=body.quantity,
            bed_feet=body.bed_feet,
            rows=body.rows,
            plant_out_date=when,
            notes=f"Succession {i + 1} of {body.count}",
        )
        _default_bed_feet(db, p)
        _fill_dates(db, p, crop)
        db.add(p)
        created.append(p)
    db.commit()
    return [_out(p) for p in created]


@router.patch("/{planting_id}", response_model=PlantingOut)
def update_planting(planting_id: int, body: PlantingUpdate, db: Session = Depends(get_db)):
    p = _get_or_404(db, planting_id)
    changes = body.model_dump(exclude_unset=True)
    if "bed_id" in changes:
        _check_bed(db, changes["bed_id"])
    for field, value in changes.items():
        setattr(p, field, value)
    db.commit()
    return _out(p)


@router.delete("/{planting_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_planting(planting_id: int, db: Session = Depends(get_db)):
    db.delete(_get_or_404(db, planting_id))
    db.commit()
