SHELL := /bin/bash

DOCS_DIR := docs
DOCS_SRC := $(DOCS_DIR)/src
DOCS_BUILD := $(DOCS_DIR)/book
FLUXOMNI_ROOT ?= ../fluxomni
RELEASE_MANIFEST ?= $(FLUXOMNI_ROOT)/public-release-manifest.json
MARKDOWNLINT ?= markdownlint-cli2

.DEFAULT_GOAL := help

.PHONY: py.lint help check.tools.docs build serve clean lint lint.ci screenshots api.docs.sync.check api.docs.sync.update release.sync.check release.sync.update docs.build docs.serve docs.clean docs.lint.links docs.lint.videos docs.lint docs.lint.ci

help:
	@echo "Fluxomni Self-Hosted: common targets"
	@echo ""
	@echo "  make build          Build mdBook docs"
	@echo "  make serve          Serve docs locally (PORT=3000 by default)"
	@echo "  make clean          Remove generated docs/book output"
	@echo "  make lint           Build + local link lint (+ markdownlint if installed)"
	@echo "  make lint.ci        Strict lint for CI (requires markdownlint-cli2)"
	@echo "  make screenshots    Capture user-guide screenshots (requires running instance)"
	@echo "  make api.docs.sync.check   Check API docs source drift"
	@echo "  make api.docs.sync.update  Refresh API docs source snapshot"
	@echo "  make release.sync.check    Check public release manifest sync"
	@echo "  make release.sync.update   Refresh public release manifest sync"
	@echo ""
	@echo "  Compatibility aliases: docs.build docs.serve docs.clean docs.lint docs.lint.ci"

build: docs.build

serve: docs.serve

clean: docs.clean

# Python helpers: same tools and files as the installer CI job.
PY_FILES = scripts/external-nodes.py tests/test_external_nodes.py scripts/capacity-upgrade.py tests/test_capacity_upgrade.py scripts/node-credentials.py tests/test_node_credentials.py scripts/fluxomnictl.py scripts/cli_release.py scripts/cli_storage.py scripts/cli_install.py tests/test_fluxomnictl.py tests/test_cli_release.py scripts/object-storage.py tests/test_object_storage.py

py.lint:
	uvx ruff@latest check --no-cache $(PY_FILES)
	./scripts/typecheck.sh

lint: docs.lint

lint.ci: docs.lint.ci

check.tools.docs:
	@command -v mdbook >/dev/null 2>&1 || { \
		echo "Error: mdbook is required."; \
		echo "Install: cargo install mdbook"; \
		exit 1; \
	}

screenshots:
	@cd screenshots && npm install --silent && npx playwright install chromium --with-deps 2>/dev/null; \
	 npx playwright test

api.docs.sync.check:
	@python3 scripts/sync-api-docs-from-fluxomni.py --mode check --fluxomni-root "$(FLUXOMNI_ROOT)"

api.docs.sync.update:
	@python3 scripts/sync-api-docs-from-fluxomni.py --mode update --fluxomni-root "$(FLUXOMNI_ROOT)"

release.sync.check:
	@python3 scripts/sync-release-from-fluxomni.py --mode check --fluxomni-root "$(FLUXOMNI_ROOT)" --manifest "$(RELEASE_MANIFEST)"

release.sync.update:
	@python3 scripts/sync-release-from-fluxomni.py --mode update --fluxomni-root "$(FLUXOMNI_ROOT)" --manifest "$(RELEASE_MANIFEST)"

docs.build: check.tools.docs
	@mdbook build $(DOCS_DIR)

docs.serve: check.tools.docs
	@mdbook serve $(DOCS_DIR) --hostname 127.0.0.1 --port $${PORT:-3000}

docs.clean:
	@rm -rf $(DOCS_BUILD)

docs.lint.links:
	@./scripts/check-md-links.sh $(DOCS_SRC)

docs.lint: check.tools.docs docs.build docs.lint.links
	@if command -v $(firstword $(MARKDOWNLINT)) >/dev/null 2>&1; then \
		$(MARKDOWNLINT); \
	else \
		echo "Skipping markdown style lint (markdownlint-cli2 not installed)."; \
		echo "Install: npm install -g markdownlint-cli2"; \
	fi

docs.lint.videos:
	@python3 -m unittest discover -s scripts -p test_docs_videos.py
	@python3 scripts/check_docs_videos.py

docs.lint.ci: check.tools.docs docs.build docs.lint.links docs.lint.videos
	@command -v $(firstword $(MARKDOWNLINT)) >/dev/null 2>&1 || { \
		echo "Error: markdownlint-cli2 is required for CI lint."; \
		echo "Install: npm install -g markdownlint-cli2"; \
		exit 1; \
	}
	@$(MARKDOWNLINT)
