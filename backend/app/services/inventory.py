"""Seed inventory rules, modelled on IT asset management.

- Each seed lot is an asset with a tag (SEED-00042), a storage location and a lifecycle state.
- Stock changes only through ledger transactions, so the history doubles as an audit trail.
- Physical counts reconcile the books the way a cycle count does in an IT asset register.

Pure functions only; the router handles the database.
"""

from dataclasses import dataclass

GRAMS_PER_OZ = 28.3495
GRAMS_PER_LB = 453.592

# Sign applied to the (positive) quantity a user enters for each kind of transaction.
OUTBOUND = {"sow", "dispose", "germ_test"}
INBOUND = {"receive"}


def asset_tag(lot_id: int, prefix: str = "SEED") -> str:
    return f"{prefix}-{lot_id:05d}"


def signed_quantity(kind: str, quantity: float) -> float:
    """Ledger sign convention: receipts add, uses remove, adjustments carry their own sign."""
    if kind in OUTBOUND:
        return -abs(quantity)
    if kind in INBOUND:
        return abs(quantity)
    return quantity


def to_grams(quantity: float, unit: str) -> float | None:
    if unit == "g":
        return quantity
    if unit == "oz":
        return quantity * GRAMS_PER_OZ
    if unit == "lb":
        return quantity * GRAMS_PER_LB
    return None


def to_seeds(quantity: float, unit: str, seeds_per_gram: float | None) -> float | None:
    """Convert a lot quantity to a seed count, if possible."""
    if unit == "seeds":
        return quantity
    grams = to_grams(quantity, unit)
    if grams is None or not seeds_per_gram:
        return None
    return grams * seeds_per_gram


def from_seeds(seeds: float, unit: str, seeds_per_gram: float | None) -> float | None:
    """Convert a seed count to the lot's unit (inverse of to_seeds)."""
    if unit == "seeds":
        return seeds
    if not seeds_per_gram:
        return None
    grams = seeds / seeds_per_gram
    factor = {"g": 1.0, "oz": GRAMS_PER_OZ, "lb": GRAMS_PER_LB}.get(unit)
    return grams / factor if factor else None


@dataclass(frozen=True)
class Lifecycle:
    state: str  # active | low | expiring | expired | depleted | retired
    expires_year: int | None


def lifecycle(
    on_hand: float,
    packed_for_year: int | None,
    seed_life_years: int | None,
    current_year: int,
    retired: bool = False,
    low_threshold: float | None = None,
) -> Lifecycle:
    """Lifecycle state, in priority order: retired, depleted, expired, expiring, low, active."""
    expires = (
        packed_for_year + seed_life_years
        if packed_for_year is not None and seed_life_years is not None
        else None
    )
    if retired:
        state = "retired"
    elif on_hand <= 0:
        state = "depleted"
    elif expires is not None and current_year > expires:
        state = "expired"
    elif expires is not None and current_year == expires:
        state = "expiring"
    elif low_threshold is not None and on_hand < low_threshold:
        state = "low"
    else:
        state = "active"
    return Lifecycle(state, expires)


USABLE = {"active", "low", "expiring"}


@dataclass(frozen=True)
class LotStock:
    lot_id: int
    seeds_on_hand: float | None
    packed_for_year: int | None
    state: str


def pick_lots_fifo(lots: list[LotStock], seeds_needed: float) -> list[tuple[int, float]]:
    """Choose lots to sow from, oldest first (first in, first out), like issuing stock.

    Skips lots that are expired, depleted, retired or have no seed count. Returns
    (lot_id, seeds) pairs; the total may fall short if there isn't enough stock.
    """
    usable = [
        lot for lot in lots
        if lot.state in USABLE and lot.seeds_on_hand and lot.seeds_on_hand > 0
    ]
    usable.sort(key=lambda lot: (lot.packed_for_year or 9999, lot.lot_id))
    picks: list[tuple[int, float]] = []
    remaining = seeds_needed
    for lot in usable:
        if remaining <= 0:
            break
        take = min(remaining, lot.seeds_on_hand or 0)
        picks.append((lot.lot_id, take))
        remaining -= take
    return picks


def germination_rate(sown: int, sprouted: int) -> float:
    if sown <= 0:
        raise ValueError("sown must be positive")
    return round(min(sprouted, sown) / sown * 100, 1)
