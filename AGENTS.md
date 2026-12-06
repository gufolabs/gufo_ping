# AGENTS.md — Gufo Ping

Gufo Ping (Gufo Labs) is an accelerated Python asyncio IPv4/IPv6 ping implementation. A typed async API in `gufo.ping` wraps a Rust core (PyO3) compiled as the in-tree extension `gufo.ping._fast`; it sends ICMP probes over RAW sockets and, on Linux, DGRAM sockets. Python >= 3.11 (CI: 3.11–3.15), Rust 1.100.1, PyO3 0.30, ruff 0.17.6, mypy 2.4.1, BSD-3-Clause.

## Dev environment

- Reference environment is the VS Code devcontainer (`.devcontainer/devcontainer.json`, root `Dockerfile`, target `dev`); `scripts/run-dev <cmd>` execs a command in the running container from any worktree.
- Setup: `pip install -e .[build,docs,ipython,lint,test]`, then `python -m pip install --editable .` (builds the Rust extension).
- Rust toolchain: `./tools/build/setup-rust.sh` (pinned 1.100.1; respects `RUST_ARCH`).
- Tests run with `PYTHONPATH=src` set (CI env var; devcontainer `containerEnv`) unless the package is pip-installed editable.

## Build & test

- After touching any `src/*.rs`, rebuild the extension before running Python tests: `python -m pip install --editable .` — otherwise pytest imports a stale `_fast*.so` built in-tree (`inplace = true`).
- Python tests: `pytest tests/`. RAW-socket tests need root; CI runs `sudo pytest tests/` — do the same locally on POSIX when RAW probes fail with permission errors.
- Coverage (as in CI): `pytest --cov --cov-branch --cov-report=xml tests/`; branch coverage is uploaded to Codecov.
- Lint (exact CI invocations): `ruff format --check examples/ src/ tests/`, `ruff check -q examples/ src/ tests/`, `mypy src/` (strict mode comes from `[tool.mypy]` in pyproject).
- Rust (exact CI invocations): `cargo fmt --check`, `cargo clippy`, `cargo test` (unit tests live in `src/proto.rs`).
- Distribution: `python -m build --sdist --wheel` or `./tools/build/build-sdist.sh`; wheels via `./tools/build/build-linux.sh <image>` and cibuildwheel (see `.github/workflows/package.yml`).
- Docs: `mkdocs serve` (Material theme; site output goes to `dist/docs/`).

## Validation

- Run all development tools strictly inside the devcontainer via `./scripts/run-dev`; never invoke `ruff`, `mypy`, `pytest`, or `cargo` directly on the host.
- After Python changes, run `./scripts/run-dev ruff format --check examples/ src/ tests/`, `./scripts/run-dev ruff check -q examples/ src/ tests/`, and `./scripts/run-dev mypy src/`.
- After Rust changes, rebuild the extension first (`./scripts/run-dev python -m pip install --editable .`), then `./scripts/run-dev cargo fmt --check`, `./scripts/run-dev cargo clippy`, and `./scripts/run-dev cargo test`.
- Before finishing, run `./scripts/run-dev pytest tests/` (`sudo` inside the container for RAW-socket tests).
- Do not consider the work complete until these commands pass.

## Layout

- `src/` doubles as the Python package root (`src/gufo/ping/`) and the Rust crate root (`src/lib.rs`, `src/{error,proto,session,slice,socket,timer}.rs`, `src/filter/`); the `[[tool.setuptools-rust.ext-modules]]` entry links them.
- `tests/` mixes functional tests (`test_ping`, `test_socket`, `test_cli`) with self-tests (`test_ci`, `test_docs`, `test_project`); `examples/` are linted scripts; `tools/build/` holds release build scripts; `docs/` is MkDocs.

## Conventions

- Every Python/Rust file starts with a banner header: `Gufo Ping: <what>` + `Copyright (C) 2022-26, Gufo Labs`.
- **Copyright year:** When modifying a module, update the copyright year in its header (e.g., `# Copyright (C) 2022-26, Gufo Labs`) to the current year, if it has not already been updated for this year.
- Python imports are grouped under comment headers: `# Python modules`, `# Third-party modules`, `# Gufo Labs modules`.
- Ruff: line-length 79, Google docstring convention, broad lint set (ANN, S, B, PLR, SIM, …) with `fix = true`; package is fully typed (`py.typed`, mypy strict).
- The version lives in two places and must be bumped together: `__version__` in `src/gufo/ping/__init__.py` (drives the setuptools dynamic version) and `version` in `Cargo.toml`.
- `CHANGELOG.md` follows Keep a Changelog; new entries go under `## [Unreleased]` (categories: Added/Changed/Removed/Infrastructure).
- Commit titles are single-line (no body), imperative mood, kept under 100 characters, often with issue refs: `Fix #52 close socket handlers correctly`, or component-prefixed: `ci: Bump GitHub Actions to latest majors`. A separate review pass produces the detailed PR description.

## Pitfalls

- `tests/test_ci.py` pins exact GitHub Actions versions (e.g. `actions/checkout@v7`); bumping an action in any workflow without updating its `VERSIONS` list fails CI.
- `tests/test_project.py` enforces a fixed required-files list (mkdocs.yml, CITATION.cff, docs/dev/*.md, .github templates, …) — deleting or renaming any of them breaks the suite.
- `tests/test_docs.py` enforces Markdown rules on `docs/**/*.md`: link definitions must be unique and all used; IETF links must use `https://www.rfc-editor.org/rfc/<n>.html`, never `datatracker.ietf.org`.
- `docs/reference/` pages and `SUMMARY.md` are generated at build time by `docs/gen_doc_stubs.py` (mkdocs-gen-files) — never edit them by hand.
- Ruff line length is 79, not 88; `[tool.ruff] target-version = "py39"` predates the 3.11 requirement — leave it as-is.
- DGRAM ICMP probes are Linux-only; `SelectionPolicy` picks the probe method, so behavior differs per platform — keep tests platform-aware like the existing ones.
