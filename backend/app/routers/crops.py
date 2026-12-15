from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Crop, HarvestRecord, SeedLot
from app.schemas import CropIn, CropOut

router = APIRouter(prefix="/api/crops", tags=["crops"])


def get_crop_or_404(db: Session, crop_id: int) -> Crop:
    crop = db.get(Crop, crop_id)
    if crop is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Crop not found")
    return crop


@router.get("", response_model=list[CropOut])
def list_crops(db: Session = Depends(get_db)):
    return db.scalars(select(Crop).order_by(Crop.name, Crop.variety)).all()


@router.post("", response_model=CropOut, status_code=status.HTTP_201_CREATED)
def create_crop(body: CropIn, db: Session = Depends(get_db)):
    crop = Crop(**body.model_dump())
    db.add(crop)
    db.commit()
    db.refresh(crop)
    return crop


@router.put("/{crop_id}", response_model=CropOut)
def update_crop(crop_id: int, body: CropIn, db: Session = Depends(get_db)):
    crop = get_crop_or_404(db, crop_id)
    for field, value in body.model_dump().items():
        setattr(crop, field, value)
    db.commit()
    return crop


@router.delete("/{crop_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_crop(crop_id: int, db: Session = Depends(get_db)):
    crop = get_crop_or_404(db, crop_id)
    if crop.plantings:
        raise HTTPException(status.HTTP_409_CONFLICT, "Crop is used by plantings")
    for model, what in ((SeedLot, "seed lots"), (HarvestRecord, "harvest records")):
        if db.scalar(select(model.id).where(model.crop_id == crop_id).limit(1)) is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, f"Crop has {what}")
    db.delete(crop)
    db.commit()
