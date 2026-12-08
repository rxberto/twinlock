# Twinlock tasks. Works with GNU make 3.81 (macOS) and newer.
# Every target is quiet when things go well and prints the tool output when they do not.

.SILENT:
.PHONY: help setup check fix test-all test-python demo report twin web web-demo web-test screenshots ui evals fuzz compare

UV := $(shell command -v uv 2>/dev/null || echo $(HOME)/.local/bin/uv)
RUN := $(UV) run --locked --quiet
# Runs a command and shows its output only if it fails.
QUIET = out=$$($(1) 2>&1) || { printf '%s\n' "$$out"; echo "make: '$(2)' failed"; exit 1; }

help:
	echo "make setup     install everything (uv, Python, dependencies)"
	echo "make check     style, types and fast tests"
	echo "make fix       fix style and formatting"
	echo "make test-all  every test, slow and browser ones included"
	echo "make demo      scan the example capture of a small office"
	echo "make report    write the example report (Spanish) to informe-ejemplo.html"
	echo "make twin      build the example bank in bank.db and show what changed in a month"
	echo "make web       build the interface that 'twinlock ui' serves (needs Node 22+)"
	echo "make ui        build the example bank and open it in the interface"
	echo "make web-demo  build the public demo (example bank, no server) in web/dist-demo"
	echo "make web-test  browser tests of the interface (Playwright, Chromium)"
	echo "make evals     20 questions to Claude about the example bank (SPENDS MONEY, cap \$$5; not in CI)"
	echo "make screenshots  the README pictures of the interface, light and dark"
	echo "make fuzz      hostile inputs on every way in (FUZZ_MINUTES=60 for the full hour)"
	echo "make compare   Twinlock, Zeek and tshark on the same captures (needs Docker)"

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

test-all: test-python web-test

# Everything but the browser: what CI runs on Ubuntu and macOS (the web job runs web-test).
test-python: check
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

# The interface. npm ci installs exactly what web/package-lock.json pins.
WEB_DEPS := web/node_modules/.package-lock.json

$(WEB_DEPS): web/package.json web/package-lock.json
	$(call QUIET,npm --prefix web ci --no-audit --no-fund,npm ci)

web: $(WEB_DEPS)
	$(call QUIET,npm --prefix web run build,web build)

web-demo: $(WEB_DEPS)
	$(call QUIET,$(RUN) python scripts/web_demo_data.py web/demo-public/demo,demo data)
	$(call QUIET,npm --prefix web run build:demo,web demo build)

web-test: web web-demo
	cd web && npx playwright test --trace off --reporter=dot

screenshots: web-demo
	cd web && TWINLOCK_SCREENSHOTS=1 npx playwright test --trace off

ui: web twin
	$(RUN) twinlock ui --db bank.db

# Spends money from your Anthropic account (at most EVALS_CAP dollars): never in CI.
EVALS_CAP ?= 5
evals:
	$(RUN) --extra agent python scripts/evals.py --cap $(EVALS_CAP)

# Hostile inputs on every way in; findings go to fuzz-findings/ (see scripts/fuzz.py).
FUZZ_MINUTES ?= 2
FUZZ_SEED ?= 1
fuzz:
	$(RUN) python scripts/fuzz.py --minutes $(FUZZ_MINUTES) --seed $(FUZZ_SEED)

compare:
	$(RUN) python scripts/compare.py
