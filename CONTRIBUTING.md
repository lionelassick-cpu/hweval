# Contributing

Thank you for considering a contribution. The project values verifiable statements over feature
count: a small test module that is correct, documented and tested is preferred to a broad one.

## Set-up

```sh
python -m venv .venv && . .venv/bin/activate
pip install -e '.[science,dev]'
pytest && ruff check src tests scripts && ruff format --check src tests scripts && mypy
```

## Ground rules

- **No invented data.** Software tests use fixtures that are visibly synthetic
  (`synthetic=True`, `tests/conftest.py`). Never add example reports with made-up measurements.
- **No identifiers.** Do not commit raw data from real machines (`reports/private/` is ignored).
  Fixture trees must not contain real serial numbers, addresses or host names.
- **Safety first.** New tests state their risk class honestly; anything that changes system
  state, needs privileges, records audio/video or sends traffic to external hosts is not accepted
  as an automatic test. See [docs/safety.md](docs/safety.md).
- **Claims need evidence.** A finding separates observation, hypothesis and verified cause.
- Keep the architecture simple; discuss larger changes in an issue first.

## Adding a test module or hardware support

Follow [docs/extending.md](docs/extending.md). A pull request for a test module contains: the
module, software tests with fixture data, regenerated `docs/test-modules.md`
(`python scripts/gen_test_docs.py`) and, if the data model changed, the regenerated schema
(`python scripts/export_schemas.py`). State on which hardware you ran it, if at all.

## Commit and review

- One logical change per pull request, with a description of what was verified and how.
- CI must pass: lint, format, types, tests, schema check. CI runs on virtual machines; its output
  is never a hardware measurement.
