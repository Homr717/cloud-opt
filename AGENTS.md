# Quenvir repository map

- `src/quenvir/models.py`: shared Pydantic models.
- `src/quenvir/collectors/`: read-only cloud inventory and metric collection.
- `src/quenvir/engine/`: right-sizing, forecasting, anomaly detection, and Spot risk calculations.
- `src/quenvir/report.py`: report aggregation, terminal rendering, and Markdown/JSON exports.
- `src/quenvir/cli.py`: the `quenvir` command line app.
- `tests/`: Python unit and CLI tests.
- `web/`: standalone React/Vite buyer demo dashboard.

## Coding rules

- Use Python 3.11+, full type hints, and Pydantic v2.
- AWS collection is strictly read-only and uses describe/get APIs.
- Keep the Python package and web demo independent; the web app consumes local sample JSON.
- Keep runtime dependencies limited to boto3, Pydantic, Typer, and Rich.

## Commands

- Install: `pip install -e ".[dev]"`
- Test: `pytest`
- Mock audit: `quenvir audit --provider aws --region us-east-1 --mock`
- Mock executive report: `quenvir full-report --provider aws --region us-east-1 --mock`
- Web demo: `cd web && npm install && npm run dev`

## Provider boundaries

Keep GCP and Azure collectors in their own modules under `quenvir/collectors/`. Intelligence engines consume provider-neutral models and do not make cloud API calls.
