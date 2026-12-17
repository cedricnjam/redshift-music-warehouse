.PHONY: install test lint cluster-up cluster-down tables etl
install:
	pip install -e ".[dev]"
test:
	pytest
lint:
	ruff check .
cluster-up:
	python -m redshift_dwh.iac --create TRUE --delete FALSE
cluster-down:
	python -m redshift_dwh.iac --create FALSE --delete TRUE
tables:
	python -m redshift_dwh.create_tables
etl:
	python -m redshift_dwh.etl
