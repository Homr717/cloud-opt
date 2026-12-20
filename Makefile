.PHONY: install test demo version web-dev web-build

install:
	pip install -e ".[dev]"

test:
	pytest -v

demo:
	quenvir full-report --provider aws --region us-east-1 --mock

version:
	quenvir version

web-dev:
	cd web && npm run dev

web-build:
	cd web && npm run build
