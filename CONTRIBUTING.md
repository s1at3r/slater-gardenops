# Contributing to Slater GardenOps

Thanks for helping! Gardeners, makers and developers are all welcome here.

## Ways to help

- **Report a bug or suggest a feature** using the issue templates.
- **Improve crop data.** Timings in `backend/app/seed.py` are typical seed-packet values. If you
  grow somewhere with a very different climate, regional notes are valuable.
- **Share a sensor recipe** for hardware you've connected (add it to `docs/sensors.md`).
- **Write code or docs.** Issues labelled `good first issue` are a good place to start.

## Development setup

See the *Development* section of the [README](README.md). Before opening a pull request:

```bash
cd backend && ruff check . && pytest
cd frontend && npm run build
```

CI runs the same checks on every pull request.

## Pull requests

1. Fork the repo and create a branch from `main` (`feature/rotation-planner`, `fix/frost-date`).
2. Keep each PR focused on one change, and add or update tests for backend behaviour.
3. Describe *what* changed and *why* in the PR. Screenshots help for UI changes.
4. A maintainer will review. Small follow-up commits are fine; we squash on merge.

For larger changes (new modules, schema changes, new dependencies) please open an issue first so
we can agree on the approach before you invest the time.

## Conventions

- **Python:** type hints, `ruff` for lint and formatting, line length 100.
- **TypeScript:** `strict` mode, function components and hooks, no UI framework dependency.
- **Units:** sensor data is stored in metric; garden sizes in feet. Convert at the edges (UI).
- **Commits:** short imperative subject lines ("Add rotation warning to planner").

## Code of conduct

Everyone taking part is expected to follow our [Code of Conduct](CODE_OF_CONDUCT.md).
