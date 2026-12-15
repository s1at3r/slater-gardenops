# Seed inventory

GardenOps tracks seed the way an IT team tracks hardware: each **seed lot** is an asset with a
tag, a location, an owner record and a lifecycle, and its quantity can only change through
logged transactions.

## Concepts

| IT asset management | GardenOps |
| --- | --- |
| Asset | A seed lot: one packet, bag or batch of saved seed |
| Asset tag | `SEED-00042`, assigned automatically (or your own tag, if unique) |
| Location | Storage location, e.g. "Fridge bin 2" |
| Lifecycle | `active` → `expiring` → `expired`; `depleted` at zero stock; `retired` when written off |
| Warranty / end of life | Packed-for year + the crop's seed life in years |
| Check-out | `sow`: seed issued to a planting |
| Cycle count | `count`: physical count; the ledger records the difference |
| Change log | The ledger. Entries are never edited; corrections are `adjust` entries |
| Decommission | Retire: remaining stock is written off and history kept |

## Ledger entry types

| Kind | Effect | Notes |
| --- | --- | --- |
| `receive` | + | Created automatically when a lot is checked in; also for top-ups |
| `sow` | − | Optionally linked to a planting |
| `germ_test` | − | Seeds used by a germination test; updates the lot's germination % |
| `count` | ± | Reconciles the books to a physical count |
| `adjust` | ± | Manual correction with a note |
| `dispose` | − | Composted, given away, spilled |

On-hand stock is the sum of the ledger, in the lot's unit (seeds, g, oz or lb). Lots weighed in
grams or ounces need a **seeds-per-gram** figure (seed catalogs list it) to compare against
planting needs.

## Planning

**Stock vs plan** totals usable lots per crop and compares them with the seeds or plug cells
needed by this season's *planned* plantings (bed-feet × rows ÷ spacing, adjusted for
germination). Statuses:

- **OK**: enough seed, and above the crop's minimum stock if one is set
- **Reorder**: enough for the plan, but what's left falls below the minimum
- **Short**: not enough for planned sowings
- **No stock** / **Unknown**: no usable lots, or lots without a seed count

**Sow from inventory** (Crop planner) issues seed for a planting from the oldest usable lot
first (FIFO), splitting across lots when needed, and marks the planting sown or started.

## Labels

The Labels tab prints asset labels 3 across on letter paper (2⅝ × 1 in, Avery 5160-style).
Type or scan a tag in the search box to open that lot. USB barcode scanners act as keyboards,
so they work with the search box once labels carry a barcode (on the roadmap).

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET / POST | `/api/seeds/lots` | Register; check in a lot |
| GET / PUT | `/api/seeds/lots/{id}` | Lot detail with ledger; edit attributes |
| GET | `/api/seeds/lots/by-tag/{tag}` | Look up by asset tag |
| POST | `/api/seeds/lots/{id}/transactions` | `sow`, `adjust`, `dispose`, `receive` |
| POST | `/api/seeds/lots/{id}/count` | Physical count |
| POST | `/api/seeds/lots/{id}/germ-test` | Germination test |
| POST | `/api/seeds/lots/{id}/retire` | Retire a lot |
| GET | `/api/seeds/summary` | Stock vs plan per crop |
| GET | `/api/seeds/transactions` | Inventory-wide audit log |
| POST | `/api/seeds/sow-planting/{planting_id}` | Issue seed to a planting (FIFO) |
