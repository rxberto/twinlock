# Twinlock tasks. Works with GNU make 3.81 (macOS) and newer.
# Every target is quiet when things go well and prints the tool output when they do not.

.SILENT:
.PHONY: help setup check fix test-all demo report twin

UV := $(shell command -v uv 2>/dev/null || echo $(HOME)/.local/bin/uv)
RUN := $(UV) run --locked --quiet
# Runs a command and shows its output only if it fails.
QUIET = out=$$($(1) 2>&1) || { printf '%s\n' "$$out"; echo "make: '$(2)' failed"; exit 1; }

help:
	echo "make setup     install everything (uv, Python, dependencies)"
	echo "make check     style, types and fast tests"
	echo "make fix       fix style and formatting"
	echo "make test-all  every test, slow ones included"
	echo "make demo      scan the example capture of a small office"
	echo "make report    write the example report (Spanish) to informe-ejemplo.html"
	echo "make twin      build the example bank in bank.db and show what changed in a month"

setup:
	if [ ! -x "$(UV)" ]; then \
		echo "Installing uv from https://astral.sh/uv ..."; \
		installer=$$(mktemp) || exit 1; \
		curl -LsSf https://astral.sh/uv/install.sh -o "$$installer" \
			|| { echo "make: could not download the uv installer"; rm -f "$$installer"; exit 1; }; \
		sh "$$installer" >/dev/null || { rm -f "$$installer"; exit 1; }; \
		rm -f "$$installer"; \
	fi
	$(call QUIET,$(UV) sync --locked,uv sync)

check:
	$(call QUIET,$(RUN) ruff check .,ruff check)
	$(call QUIET,$(RUN) ruff format --check .,ruff format)
	$(call QUIET,$(RUN) mypy,mypy)
	$(call QUIET,$(RUN) pytest -q --tb=short -m "not slow",pytest)

fix:
	$(RUN) ruff format --quiet .
	$(RUN) ruff check --fix --quiet .

test-all: check
	$(call QUIET,$(RUN) pytest -q --tb=short,pytest (all))
	$(call QUIET,python3 scripts/repo_status.py --check,repo_status)

demo:
	$(RUN) twinlock scan examples/office.pcapng

report:
	$(RUN) twinlock report examples/office.pcapng examples/probe.json -o informe-ejemplo.html

twin:
	rm -f bank.db
	$(RUN) twinlock twin bench --db bank.db >/dev/null
	$(RUN) twinlock twin changes --db bank.db --from 2026-10-31 --to 2026-11-30
