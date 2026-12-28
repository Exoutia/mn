version := `uv version --short`
bin_dir := env_var("HOME") + "/.local/bin"

default: check

# Run dev build using isolated cal config folder
dev *args:
    MN_CONFIG_DIR=./.dev_config uv run mn {{args}}

nvim *args:
    #!/usr/bin/env bash
    source ./.venv/bin/activate
    exec {{env('EDITOR', 'nvim')}} {{args}}

# Run Ruff linter and formatter check
lint:
    uv run ruff check .
    uv run ruff format --check .

# Auto-fix lint and formatting issues
fix:
    uv run ruff check --fix .
    uv run ruff format .

# Run all quality checks (lint + tests)
check: lint test

test:
    uv run pytest --cov=mn --cov-report=term-missing --cov-fail-under=90

# Run tests with line-by-line coverage report
cov:
    uv run pytest --cov=mn --cov-report=term-missing --cov-fail-under=90


del_dev_config:
  rm -rf ./.dev_config

del_dev_journal:
  rm -rf ./Notes/journal

del_dev_env: del_dev_config del_dev_journal

# Run tests, generate interactive HTML/CSS coverage report, and open in browser
cov-html:
    uv run pytest --cov=mn --cov-report=term-missing --cov-report=html --cov-fail-under=90
    xdg-open htmlcov/index.html

# Ensure we are on clean 'main' branch before releasing
_check-release-ready:
    #!/usr/bin/env bash
    set -euo pipefail
    if ! git rev-parse --verify HEAD >/dev/null 2>&1; then
        echo "❌ Deploy blocked: No commits found. Make your initial commit on 'main' first."
        exit 1
    fi
    branch=$(git rev-parse --abbrev-ref HEAD)
    if [[ "$branch" != "main" ]]; then
        echo "❌ Deploy blocked: Switch to 'main' branch first (current: '$branch')."
        exit 1
    fi
    if [[ -n $(git status --porcelain) ]]; then
        echo "❌ Deploy blocked: Commit or stash uncommitted changes first."
        exit 1
    fi

deploy: _check-release-ready check
    -uv tool uninstall mn
    uv tool install --force --reinstall .
    cp "{{bin_dir}}/mn" "{{bin_dir}}/mn-v{{version}}"
    @echo "✅ Deployed clean main build: mn v{{version}}"
