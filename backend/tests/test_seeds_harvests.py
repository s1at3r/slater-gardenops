"""Seed inventory (assets + ledger) and harvest tracking endpoints."""

from datetime import date

YEAR = date.today().year


def _crop_id(client, name):
    return next(c["id"] for c in client.get("/api/crops").json() if c["name"] == name)


def _receive(client, crop, qty, **kw):
    r = client.post("/api/seeds/lots", json={"crop_id": _crop_id(client, crop),
                                              "quantity_received": qty, **kw})
    assert r.status_code == 201, r.text
    return r.json()


def _bed(client, length):
    return client.post("/api/beds", json={"name": f"Bed {length}", "length_ft": length}).json()


# ---------- seed lots as assets ----------
def test_receive_assigns_tag_and_ledger(client):
    lot = _receive(client, "Lettuce", 1000, vendor="Johnny's", packed_for_year=YEAR,
                   storage_location="Fridge bin 2")
    assert lot["asset_tag"] == f"SEED-{lot['id']:05d}"
    assert lot["on_hand"] == 1000 and lot["seeds_on_hand"] == 1000
    assert lot["state"] == "active" and lot["expires_year"] == YEAR + 3
    assert [t["kind"] for t in lot["transactions"]] == ["receive"]

    found = client.get(f"/api/seeds/lots/by-tag/{lot['asset_tag'].lower()}").json()
    assert found["id"] == lot["id"]


def test_custom_tags_must_be_unique(client):
    _receive(client, "Kale", 200, asset_tag="KALE-01")
    r = client.post("/api/seeds/lots", json={
        "crop_id": _crop_id(client, "Kale"), "quantity_received": 5, "asset_tag": "KALE-01"})
    assert r.status_code == 409


def test_ledger_sow_count_germ_test_and_overdraw(client):
    lot = _receive(client, "Lettuce", 1000)
    url = f"/api/seeds/lots/{lot['id']}"

    r = client.post(f"{url}/transactions", json={"kind": "sow", "quantity": 100})
    assert r.status_code == 201 and r.json()["on_hand"] == 900

    overdraw = client.post(f"{url}/transactions", json={"kind": "sow", "quantity": 5000})
    assert overdraw.status_code == 409

    r = client.post(f"{url}/count", json={"counted": 850})
    count = r.json()["transactions"][0]
    assert count["kind"] == "count" and count["quantity"] == -50
    assert r.json()["on_hand"] == 850

    r = client.post(f"{url}/germ-test", json={"sown": 20, "sprouted": 17}).json()
    assert r["germination_pct"] == 85.0 and r["germ_tested_on"] == date.today().isoformat()
    assert r["on_hand"] == 830

    log = client.get("/api/seeds/transactions").json()
    assert [t["kind"] for t in log][:4] == ["germ_test", "count", "sow", "receive"]
    assert log[0]["asset_tag"] == lot["asset_tag"]


def test_retire_instead_of_delete_when_used(client):
    lot = _receive(client, "Spinach", 300)
    url = f"/api/seeds/lots/{lot['id']}"
    client.post(f"{url}/transactions", json={"kind": "sow", "quantity": 10})
    assert client.delete(url).status_code == 409
    retired = client.post(f"{url}/retire").json()
    assert retired["state"] == "retired" and retired["on_hand"] == 0
    assert client.get("/api/seeds/lots").json() == []  # hidden unless include_retired
    assert len(client.get("/api/seeds/lots?include_retired=true").json()) == 1

    fresh = _receive(client, "Spinach", 5)  # receipt only, so it can be deleted
    assert client.delete(f"/api/seeds/lots/{fresh['id']}").status_code == 204


def test_weight_lots_and_expiry(client):
    carrots = _receive(client, "Carrot", 2, unit="g", seeds_per_gram=800)
    assert carrots["seeds_on_hand"] == 1600
    onion = _receive(client, "Onion", 100, packed_for_year=YEAR - 3)  # 1-year seed life
    assert onion["state"] == "expired"


def test_summary_and_sow_planting_fifo(client):
    old = _receive(client, "Lettuce", 500, packed_for_year=YEAR - 2)
    new = _receive(client, "Lettuce", 600, packed_for_year=YEAR)
    _receive(client, "Onion", 100, packed_for_year=YEAR - 3)  # expired: doesn't count
    bed = _bed(client, 100)
    planting = client.post("/api/plantings", json={
        "crop_id": _crop_id(client, "Lettuce"), "bed_id": bed["id"]}).json()
    assert planting["seeds_or_cells"] == 750

    rows = {r["crop"]: r for r in client.get("/api/seeds/summary").json()}
    assert rows["Lettuce"]["seeds_on_hand"] == 1100
    assert rows["Lettuce"]["seeds_needed"] == 750
    assert rows["Lettuce"]["status"] == "ok"
    assert rows["Lettuce"]["oldest_usable_tag"] == old["asset_tag"]
    assert rows["Onion"]["status"] == "no_stock"

    r = client.post(f"/api/seeds/sow-planting/{planting['id']}")
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["seeds_issued"] == 750 and out["shortfall"] == 0
    assert [(t["asset_tag"], t["quantity"]) for t in out["transactions"]] == [
        (old["asset_tag"], -500), (new["asset_tag"], -250)]

    assert client.get(f"/api/seeds/lots/{old['id']}").json()["state"] == "depleted"
    statuses = {p["id"]: p["status"] for p in client.get("/api/plantings").json()}
    assert statuses[planting["id"]] == "sown"


def test_summary_flags_shortfall(client):
    _receive(client, "Lettuce", 100)
    bed = _bed(client, 100)
    client.post("/api/plantings", json={"crop_id": _crop_id(client, "Lettuce"),
                                        "bed_id": bed["id"]})
    [row] = [r for r in client.get("/api/seeds/summary").json() if r["crop"] == "Lettuce"]
    assert row["status"] == "short" and row["shortfall"] == 650


# ---------- harvests ----------
def test_harvest_log_and_season_summary(client):
    bed = _bed(client, 50)
    planting = client.post("/api/plantings", json={
        "crop_id": _crop_id(client, "Tomato"), "bed_id": bed["id"], "status": "growing"}).json()

    r = client.post("/api/harvests", json={
        "planting_id": planting["id"], "quantity": 20, "unit": "lb",
        "price_per_unit": 4, "destination": "market"})
    assert r.status_code == 201, r.text
    h = r.json()
    assert h["crop_name"] == "Tomato" and h["bed_name"] == "Bed 50" and h["revenue"] == 80
    client.post("/api/harvests", json={
        "planting_id": planting["id"], "quantity": 5, "unit": "lb", "grade": "cull"})

    statuses = {p["id"]: p["status"] for p in client.get("/api/plantings").json()}
    assert statuses[planting["id"]] == "harvesting"

    s = client.get(f"/api/harvests/summary?season={YEAR}").json()
    assert s["revenue"] == 80 and s["harvests"] == 2
    [tomato] = s["by_crop"]
    assert tomato["totals"] == {"lb": 25}
    assert tomato["bed_feet"] == 50
    assert tomato["revenue_per_bed_foot"] == 1.6
    assert tomato["yield_per_bed_foot"] == {"lb": 0.5}
    assert tomato["cull_pct"] == 20.0
    assert s["by_destination"] == {"market": 80, "unspecified": 0}


def test_harvest_needs_a_crop_and_blocks_crop_delete(client):
    assert client.post("/api/harvests", json={"quantity": 1, "unit": "lb"}).status_code == 422
    basil = _crop_id(client, "Basil")
    client.post("/api/harvests", json={"crop_id": basil, "quantity": 3, "unit": "bunch"})
    assert client.delete(f"/api/crops/{basil}").status_code == 409
