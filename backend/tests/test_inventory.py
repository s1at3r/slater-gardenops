import pytest

from app.services import inventory as inv


def test_asset_tags():
    assert inv.asset_tag(7) == "SEED-00007"
    assert inv.asset_tag(123456) == "SEED-123456"


def test_signed_quantities():
    assert inv.signed_quantity("receive", 100) == 100
    assert inv.signed_quantity("sow", 40) == -40
    assert inv.signed_quantity("dispose", -5) == -5
    assert inv.signed_quantity("adjust", -3) == -3
    assert inv.signed_quantity("adjust", 3) == 3


def test_unit_conversions():
    assert inv.to_seeds(500, "seeds", None) == 500
    assert inv.to_seeds(2, "g", 800) == 1600
    assert round(inv.to_seeds(1, "oz", 100)) == 2835
    assert inv.to_seeds(2, "g", None) is None
    assert inv.from_seeds(1600, "g", 800) == 2
    assert inv.from_seeds(10, "seeds", None) == 10
    assert inv.from_seeds(10, "lb", None) is None


@pytest.mark.parametrize(
    ("on_hand", "packed", "life", "retired", "state"),
    [
        (100, 2025, 3, False, "active"),
        (100, 2024, 3, False, "expiring"),  # 2024 + 3 = 2027
        (100, 2023, 3, False, "expired"),
        (0, 2026, 3, False, "depleted"),
        (100, 2026, 3, True, "retired"),
        (100, None, None, False, "active"),  # no dates, never expires
    ],
)
def test_lifecycle(on_hand, packed, life, retired, state):
    assert inv.lifecycle(on_hand, packed, life, 2027, retired).state == state


def test_lifecycle_low_threshold_and_expiry_year():
    life = inv.lifecycle(50, 2026, 4, 2027, low_threshold=100)
    assert life.state == "low" and life.expires_year == 2030


def test_fifo_takes_oldest_usable_first():
    lots = [
        inv.LotStock(1, 300, 2027, "active"),
        inv.LotStock(2, 200, 2025, "expiring"),
        inv.LotStock(3, 999, 2020, "expired"),  # skipped
        inv.LotStock(4, 0, 2024, "depleted"),  # skipped
        inv.LotStock(5, None, 2024, "active"),  # weight-only lot, skipped
    ]
    assert inv.pick_lots_fifo(lots, 350) == [(2, 200), (1, 150)]
    assert inv.pick_lots_fifo(lots, 1000) == [(2, 200), (1, 300)]  # short by 500
    assert inv.pick_lots_fifo([], 10) == []


def test_germination_rate():
    assert inv.germination_rate(20, 17) == 85.0
    assert inv.germination_rate(10, 12) == 100.0
    with pytest.raises(ValueError):
        inv.germination_rate(0, 0)
