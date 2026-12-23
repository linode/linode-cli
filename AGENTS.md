# Repository Guide

## Priorities

- **Stay within scope.** Solve only the requested problem. Preserve unrelated
  behavior, keep tests focused, and remove unnecessary changes. Fix unrelated
  issues only when they block the requested work. Never edit during read-only
  reviews or diagnoses.
- **Favor simplicity and maintainability.** Write readable, well-structured
  code. Reuse existing functionality and avoid unnecessary abstractions,
  overengineering, and speculative features.
- **Suggest follow-ups in chat.** For unrelated, non-blocking issues, propose
  separate PRs or tickets in chat. Do not implement or open them unless asked.

## Setup

- Use `make requirements` for local setup. It installs `.[dev,obj]`; plain `.[dev]` misses `boto3`, which the object-storage plugin and tests use.
- Use a virtual environment. Check [pyproject.toml](pyproject.toml) for the Python floor and [.github/workflows/ci.yml](.github/workflows/ci.yml) for tested versions.
- On a clean machine, export `LINODE_CLI_TOKEN` before running CLI commands that should not enter interactive `configure()`. Unit tests avoid config prompts with `LINODE_CLI_TEST_MODE=1`.
- Use the [Makefile](Makefile) for current commands. `make install` installs requirements, builds, and force-installs the wheel.

## Generated Files

- This CLI is spec-driven. Runtime commands load the baked pickle at `linodecli/data-3`; `MANIFEST.in` packages that file into distributions.
- `make build` (also run by `make install` and `make lint`) rewrites `linodecli/version.py` from `LINODE_CLI_VERSION`, bakes the spec, and builds `dist/`.
- Prefer `make bake SPEC=/path/to/openapi.json` or `make bake SPEC_VERSION=<tag>`. Baking copies the new root `data-3` into `linodecli/`.
- Before baking, keep local specs and other inputs outside the [clean target](Makefile)'s deletion paths. It removes **all** matches for `data-*` and `linodecli/data-*`, plus `dist/`, `build/`, `linode_cli.egg-info/`, `linode-cli.sh`, and `baked_version` before reading the spec. `SKIP_BAKE=1` skips regeneration, not cleaning.
- The default `SPEC_VERSION=latest` uses [resolve_spec_url](resolve_spec_url) to query GitHub releases. Rate limits can fail a build or lint run; use a local spec, a pinned tag, or an authorized `GITHUB_TOKEN`.
- Manual bake: `python3 -m linodecli bake <spec> --skip-config` writes root `data-3` only; copy it to `linodecli/data-3` yourself or the package keeps the old pickle. `--skip-config` is a hidden sentinel checked in `linodecli/__init__.py` before argparse/config bootstrapping.
- Never hand-edit `linodecli/data-3` or root `data-3`; change bake logic or the source spec/extensions and rebake.
- `CLI._load_openapi_spec()` mutates parsed specs with `_normalize_content_parameters()` before `openapi3.OpenAPI(...)`; this converts OpenAPI Parameter `content` forms to top-level `schema` because the `openapi3` package does not support parameter `content` directly.

## Code Map

- Importing top-level `linodecli` has side effects: `linodecli/__init__.py` constructs a global `CLI`, loads baked ops, and may load/configure user state immediately.
- CLI entrypoints are `linodecli/__init__.py:main` and `linodecli/__main__.py`; console scripts `linode-cli`, `linode`, and `lin` all point to `linodecli:main`.
- `linodecli/cli.py` handles spec loading/baking, baked-op loading, command lookup, custom aliases, and dispatch.
- `linodecli/api_request.py` builds request URLs, request bodies, `X-Filter`, retries, version warnings, and error output.
- `linodecli/output/output_handler.py` handles table, ASCII table, delimited, JSON, and Markdown output. `linodecli/overrides.py` contains command/action/output-mode-specific display overrides.
- `linodecli/configuration/` owns config loading, interactive configuration, OAuth token flow, env token handling, and API URL overrides.
- `linodecli/plugins/` contains hand-written commands outside the generated OpenAPI surface. If you add or change a plugin, read `linodecli/plugins/README.md` for the `call(args, context)` interface and third-party `PLUGIN_NAME` requirement.
- If you touch `linodecli/baked/*.py`, read `linodecli/baked/AGENTS.md` first. Key constraint: baked model state must stay pickle-safe.

## Tests

- `make test` only runs unit tests; it is an alias for `make test-unit`.
- Use `make test-unit` for normal unit verification. It sets `LINODE_CLI_TEST_MODE=1` and `XDG_CONFIG_HOME=/tmp/linode/.config` so imports do not trigger interactive config.
- Focused unit test: `LINODE_CLI_TEST_MODE=1 XDG_CONFIG_HOME=/tmp/linode/.config pytest tests/unit/test_cli.py -k '<expr>'`.
- Unit tests for bake/parsing behavior use minimal OpenAPI fixtures in `tests/fixtures/` and helper fixtures in `tests/unit/conftest.py`; add or update a fixture there when changing generated argument/response behavior.
- Integration tests shell out to the installed `linode-cli` binary, not the source tree directly. Re-run `make install` after code changes before trusting integration results.
- Integration and smoke tests hit the real Linode API and can create or destroy resources. Run only with approval for live testing and cleanup.
- `tests/integration/conftest.py` has a session-scoped autouse firewall fixture, so even focused integration runs can create a cloud firewall before the selected test body runs.
- Focused integration run: `make test-int TEST_SUITE=domains TEST_CASE=test_create_a_domain TEST_ARGS='-v'`.
- Integration and smoke tests require `LINODE_CLI_TOKEN`. Long-running cases are skipped unless `RUN_LONG_TESTS=True` exactly. Smoke tests are `make test-smoke`.

## Lint And Format

- `make lint` runs the full build before pylint, import and formatting checks, and `twine check dist/*`.
- For quick checks without generation side effects, run style tools directly, for example `black --check linodecli tests`, `isort --check-only linodecli tests`, or `autoflake --check linodecli tests`.
- Formatting uses Black/isort with an 80-character line length. `make format` runs `black`, then `isort`, then `autoflake` and rewrites files in place.

## Workflow

- CI enforces PR titles matching `TPT-<number>: <description>` unless the PR is labeled `dependencies`, `hotfix`, `community-contribution`, or `ignore-for-release`.
- `e2e_scripts/` is a git submodule used by CI/e2e workflows, not the core CLI package. Fresh clones leave it empty until `git submodule update --init`.

## Maintaining This File

If guidance is or becomes stale, report the evidence and propose a correction. Edit this file only with explicit user approval.
