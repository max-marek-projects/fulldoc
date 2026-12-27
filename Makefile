WORKDIR = .

test:
	uv run pytest --cov=fulldoc --cov-report=term-missing .

lint:
	uv run ruff check $(WORKDIR)
	uv run ty check  $(WORKDIR)
	uv run mypy $(WORKDIR)
	uv run fulldoc

lint-fix:
	uv run ruff format $(WORKDIR)
	uv run ruff check --fix $(WORKDIR)
	uv run ty check  $(WORKDIR)
	uv run mypy $(WORKDIR)
	uv run fulldoc

req:
	uv sync --no-dev

req-dev:
	uv sync --dev

SPHINXBUILD   = sphinx-build
SOURCEDIR     = docs
BUILDDIR      = _build

html:
	uv run $(SPHINXBUILD) -b html $(SOURCEDIR) $(BUILDDIR)/html

clean:
	rm -rf $(BUILDDIR)
