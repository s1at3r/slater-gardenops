"""Seed inventory: seed lots as tracked assets with an append-only ledger."""

import uuid
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.models import Crop, Planting, SeedLot, SeedTransaction
from app.routers.plantings import _out as planting_out
from app.schemas import (
    GermTestIn,
    SeedCountIn,
    SeedCropSummary,
    SeedLotCreate,
    SeedLotDetail,
    SeedLotIn,
    SeedLotOut,
    SeedTxnIn,
    SeedTxnOut,
    SowFromInventoryOut,
)
from app.services import inventory as inv

router = APIRouter(prefix="/api/seeds", tags=["seed inventory"])


# ---------- helpers ----------
def _on_hand(lot: SeedLot) -> float:
    return round(sum(t.quantity for t in lot.transactions), 4)


def _lot_out(lot: SeedLot, detail: bool = False) -> SeedLotOut:
    on_hand = _on_hand(lot)
    seeds = inv.to_seeds(on_hand, lot.unit, lot.seeds_per_gram)
    life = inv.lifecycle(
        on_hand=seeds if seeds is not None else on_hand,
        packed_for_year=lot.packed_for_year,
        seed_life_years=lot.crop.seed_life_years,
        current_year=date.today().year,
        retired=lot.retired,
    )
    cls = SeedLotDetail if detail else SeedLotOut
    out = cls.model_validate(lot)
    out.crop_name = lot.crop.name + (f" ({lot.crop.variety})" if lot.crop.variety else "")
    out.on_hand = on_hand
    out.seeds_on_hand = round(seeds) if seeds is not None else None
    out.state = life.state
    out.expires_year = life.expires_year
    if detail:
        out.transactions = [_txn_out(t, lot.asset_tag) for t in reversed(lot.transactions)]
    return out


def _txn_out(t: SeedTransaction, tag: str | None = None) -> SeedTxnOut:
    out = SeedTxnOut.model_validate(t)
    out.asset_tag = tag
    return out


def _load(db: Session, lot_id: int) -> SeedLot:
    lot = db.scalar(
        select(SeedLot)
        .where(SeedLot.id == lot_id)
        .options(selectinload(SeedLot.transactions), selectinload(SeedLot.crop))
    )
    if lot is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Seed lot not found")
    return lot


def _all_lots(db: Session, include_retired: bool = True) -> list[SeedLot]:
    stmt = select(SeedLot).options(selectinload(SeedLot.transactions), selectinload(SeedLot.crop))
    if not include_retired:
        stmt = stmt.where(SeedLot.retired.is_(False))
    return list(db.scalars(stmt.order_by(SeedLot.asset_tag)))


def _record(db: Session, lot: SeedLot, kind: str, signed_qty: float, **kw) -> SeedTransaction:
    txn = SeedTransaction(
        lot_id=lot.id, kind=kind, quantity=signed_qty,
        occurred_at=datetime.now(timezone.utc), **kw,
    )
    db.add(txn)
    lot.transactions.append(txn)
    return txn


def _check_unique_tag(db: Session, tag: str, exclude_id: int | None = None) -> None:
    stmt = select(SeedLot.id).where(SeedLot.asset_tag == tag)
    if exclude_id is not None:
        stmt = stmt.where(SeedLot.id != exclude_id)
    if db.scalar(stmt) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Asset tag {tag} is already in use")


# ---------- register ----------
@router.get("/lots", response_model=list[SeedLotOut])
def list_lots(
    crop_id: int | None = None, include_retired: bool = False, db: Session = Depends(get_db)
):
    lots = _all_lots(db, include_retired)
    if crop_id is not None:
        lots = [lot for lot in lots if lot.crop_id == crop_id]
    return [_lot_out(lot) for lot in lots]


@router.post("/lots", response_model=SeedLotDetail, status_code=status.HTTP_201_CREATED)
def receive_lot(body: SeedLotCreate, db: Session = Depends(get_db)):
    """Check a new lot into inventory and record the receipt in its ledger."""
    if db.get(Crop, body.crop_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Crop not found")
    if body.asset_tag:
        _check_unique_tag(db, body.asset_tag)
    data = body.model_dump(exclude={"quantity_received", "asset_tag"})
    lot = SeedLot(asset_tag=body.asset_tag or f"TMP-{uuid.uuid4().hex[:12]}", **data)
    if lot.germination_pct is not None:
        lot.germ_tested_on = None  # packet value, not a test
    db.add(lot)
    db.flush()
    if not body.asset_tag:
        lot.asset_tag = inv.asset_tag(lot.id)
    _record(db, lot, "receive", body.quantity_received, note="Received")
    db.commit()
    return _lot_out(_load(db, lot.id), detail=True)


@router.get("/lots/by-tag/{tag}", response_model=SeedLotDetail)
def lookup_by_tag(tag: str, db: Session = Depends(get_db)):
    """Scan or type an asset tag to pull up the lot (case-insensitive)."""
    lot_id = db.scalar(
        select(SeedLot.id).where(func.lower(SeedLot.asset_tag) == tag.strip().lower())
    )
    if lot_id is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No seed lot tagged {tag}")
    return _lot_out(_load(db, lot_id), detail=True)


@router.get("/lots/{lot_id}", response_model=SeedLotDetail)
def read_lot(lot_id: int, db: Session = Depends(get_db)):
    return _lot_out(_load(db, lot_id), detail=True)


@router.put("/lots/{lot_id}", response_model=SeedLotDetail)
def update_lot(lot_id: int, body: SeedLotIn, db: Session = Depends(get_db)):
    """Edit a lot's attributes. Quantities can only change through the ledger."""
    lot = _load(db, lot_id)
    if db.get(Crop, body.crop_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Crop not found")
    if body.asset_tag and body.asset_tag != lot.asset_tag:
        _check_unique_tag(db, body.asset_tag, exclude_id=lot.id)
        lot.asset_tag = body.asset_tag
    for k, v in body.model_dump(exclude={"asset_tag"}).items():
        setattr(lot, k, v)
    db.commit()
    return _lot_out(_load(db, lot_id), detail=True)


@router.post("/lots/{lot_id}/retire", response_model=SeedLotDetail)
def retire_lot(lot_id: int, db: Session = Depends(get_db)):
    """Take a lot out of service but keep its history (like decommissioning an asset)."""
    lot = _load(db, lot_id)
    lot.retired = True
    on_hand = _on_hand(lot)
    if on_hand > 0:
        _record(db, lot, "dispose", -on_hand, note="Retired; remaining stock written off")
    db.commit()
    return _lot_out(_load(db, lot_id), detail=True)


@router.delete("/lots/{lot_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lot(lot_id: int, db: Session = Depends(get_db)):
    """Delete a lot entered by mistake. Lots with usage history must be retired instead."""
    lot = _load(db, lot_id)
    if any(t.kind != "receive" for t in lot.transactions):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This lot has usage history; retire it instead"
        )
    db.delete(lot)
    db.commit()


# ---------- ledger ----------
@router.post(
    "/lots/{lot_id}/transactions", response_model=SeedLotDetail, status_code=status.HTTP_201_CREATED
)
def add_transaction(lot_id: int, body: SeedTxnIn, db: Session = Depends(get_db)):
    lot = _load(db, lot_id)
    if body.kind in ("count", "germ_test"):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "Use the /count or /germ-test endpoint"
        )
    if body.quantity == 0:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Quantity can't be zero")
    if body.planting_id is not None and db.get(Planting, body.planting_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Planting not found")
    signed = inv.signed_quantity(body.kind, body.quantity)
    if _on_hand(lot) + signed < -1e-9:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Only {_on_hand(lot):g} {lot.unit} on hand; record a count if the books are wrong",
        )
    _record(db, lot, body.kind, signed, planting_id=body.planting_id, note=body.note)
    db.commit()
    return _lot_out(_load(db, lot_id), detail=True)


@router.post("/lots/{lot_id}/count", response_model=SeedLotDetail)
def physical_count(lot_id: int, body: SeedCountIn, db: Session = Depends(get_db)):
    """Reconcile the books to a physical count; the difference is logged as a `count` entry."""
    lot = _load(db, lot_id)
    before = _on_hand(lot)
    delta = round(body.counted - before, 4)
    note = f"Counted {body.counted:g} {lot.unit} (books said {before:g})"
    if body.note:
        note += f". {body.note}"
    _record(db, lot, "count", delta, note=note)
    db.commit()
    return _lot_out(_load(db, lot_id), detail=True)


@router.post("/lots/{lot_id}/germ-test", response_model=SeedLotDetail)
def germination_test(lot_id: int, body: GermTestIn, db: Session = Depends(get_db)):
    """Record a germination test: updates the lot's germination % and uses up the test seeds."""
    lot = _load(db, lot_id)
    rate = inv.germination_rate(body.sown, body.sprouted)
    used = inv.from_seeds(body.sown, lot.unit, lot.seeds_per_gram)
    note = f"Germination test: {body.sprouted}/{body.sown} sprouted ({rate:g}%)"
    if body.note:
        note += f". {body.note}"
    if used is not None:
        _record(db, lot, "germ_test", -min(used, max(_on_hand(lot), 0)), note=note)
    lot.germination_pct = rate
    lot.germ_tested_on = date.today()
    db.commit()
    return _lot_out(_load(db, lot_id), detail=True)


@router.get("/transactions", response_model=list[SeedTxnOut])
def recent_transactions(limit: int = 50, db: Session = Depends(get_db)):
    """The whole-inventory audit log, newest first."""
    rows = db.execute(
        select(SeedTransaction, SeedLot.asset_tag)
        .join(SeedLot, SeedLot.id == SeedTransaction.lot_id)
        .order_by(SeedTransaction.occurred_at.desc(), SeedTransaction.id.desc())
        .limit(min(max(limit, 1), 500))
    ).all()
    return [_txn_out(t, tag) for t, tag in rows]


# ---------- planning ----------
def _planned_needs(db: Session) -> dict[int, int]:
    """Seeds (or plug cells) needed by plantings that haven't been sown yet, by crop."""
    needs: dict[int, int] = {}
    plantings = db.scalars(
        select(Planting)
        .where(Planting.status == "planned", Planting.season >= date.today().year)
        .options(selectinload(Planting.crop), selectinload(Planting.bed))
    )
    for p in plantings:
        out = planting_out(p)
        if out.seeds_or_cells:
            needs[p.crop_id] = needs.get(p.crop_id, 0) + out.seeds_or_cells
    return needs


@router.get("/summary", response_model=list[SeedCropSummary])
def summary(db: Session = Depends(get_db)):
    """Stock per crop against what this season's planned plantings need."""
    needs = _planned_needs(db)
    by_crop: dict[int, list[SeedLotOut]] = {}
    for lot in _all_lots(db, include_retired=False):
        by_crop.setdefault(lot.crop_id, []).append(_lot_out(lot))

    crops = {c.id: c for c in db.scalars(select(Crop))}
    rows = []
    for crop_id in sorted(set(by_crop) | set(needs), key=lambda i: crops[i].name.lower()):
        crop = crops[crop_id]
        lots = [lot for lot in by_crop.get(crop_id, []) if lot.state in inv.USABLE]
        counts = [lot.seeds_on_hand for lot in lots]
        known = [c for c in counts if c is not None]
        seeds = sum(known) if known else (None if lots else 0)
        needed = needs.get(crop_id, 0)
        shortfall = max(0, round(needed - (seeds or 0))) if seeds is not None else 0

        if not lots:
            status_ = "no_stock"
        elif seeds is None:
            status_ = "unknown"  # stock in grams with no seeds-per-gram
        elif shortfall > 0:
            status_ = "short"
        elif crop.min_stock_seeds is not None and seeds - needed < crop.min_stock_seeds:
            status_ = "reorder"
        else:
            status_ = "ok"
        oldest = min(lots, key=lambda lot: (lot.packed_for_year or 9999, lot.id), default=None)
        rows.append(
            SeedCropSummary(
                crop_id=crop_id,
                crop=crop.name + (f" ({crop.variety})" if crop.variety else ""),
                lots=len(lots),
                seeds_on_hand=round(seeds) if seeds is not None else None,
                seeds_needed=needed,
                shortfall=shortfall,
                min_stock_seeds=crop.min_stock_seeds,
                status=status_,
                oldest_usable_tag=oldest.asset_tag if oldest else None,
            )
        )
    return rows


@router.post("/sow-planting/{planting_id}", response_model=SowFromInventoryOut)
def sow_planting(planting_id: int, db: Session = Depends(get_db)):
    """Check seed out to a planting, oldest usable lot first, and mark the planting sown/started."""
    planting = db.get(Planting, planting_id)
    if planting is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Planting not found")
    needed = planting_out(planting).seeds_or_cells
    if not needed:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Can't work out seeds needed: set bed-feet on the planting and rows and "
            "spacing on the crop",
        )
    lots = {lot.id: lot for lot in _all_lots(db, include_retired=False)
            if lot.crop_id == planting.crop_id}
    stock = []
    for lot in lots.values():
        out = _lot_out(lot)
        stock.append(inv.LotStock(lot.id, out.seeds_on_hand, lot.packed_for_year, out.state))

    txns = []
    issued = 0.0
    for lot_id, seeds in inv.pick_lots_fifo(stock, needed):
        lot = lots[lot_id]
        qty = inv.from_seeds(seeds, lot.unit, lot.seeds_per_gram)
        if qty is None:
            continue
        txn = _record(db, lot, "sow", -qty, planting_id=planting.id,
                      note=f"Sown for planting #{planting.id} ({planting.crop.name})")
        txns.append((txn, lot.asset_tag))
        issued += seeds
    if not txns:
        raise HTTPException(status.HTTP_409_CONFLICT, "No usable seed in inventory for this crop")

    if planting.status == "planned":
        planting.status = "started" if planting.crop.sow_method == "transplant" else "sown"
    db.commit()
    return SowFromInventoryOut(
        planting_id=planting.id,
        seeds_needed=needed,
        seeds_issued=round(issued),
        transactions=[_txn_out(t, tag) for t, tag in txns],
        shortfall=max(0, round(needed - issued)),
    )
