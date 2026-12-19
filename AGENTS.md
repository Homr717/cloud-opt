# Cloudopt architecture

- `src/cloudopt/models.py`: shared providers, findings, and report models.
- `src/cloudopt/collectors/`: read-only cloud inventory collectors; `aws.py` implements AWS checks and mock data.
- `src/cloudopt/report.py`: report aggregation, Rich rendering, and JSON export.
- `src/cloudopt/cli.py`: Typer command line entry point.
- `tests/`: unit and CLI tests.

## Coding rules

- Use Python 3.11+ with full type hints and Pydantic v2.
- AWS access must remain strictly read-only and use only `describe_*` and `get_*` API calls.
- Keep modules simple and focused. Do not add a web UI, database, forecasting, or ML code.

## Commands

- Install: `pip install -e ".[dev]"`
- Test: `pytest`
- Mock audit: `cloudopt audit --provider aws --region us-east-1 --mock`

## Future module boundaries

Keep future `forecasting`, `optimization`, `anomaly_detection`, and `spot_risk` modules separate from collectors and reporting. Future `gcp` and `azure` collectors belong under `cloudopt/collectors/`; those provider slots are intentionally empty for now.
