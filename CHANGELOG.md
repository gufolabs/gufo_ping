---
hide:
    - navigation
---
# Changelog

All notable changes to this project will be documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/)
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

To see unreleased changes, please see the [CHANGELOG on the main branch guide](https://github.com/gufolabs/gufo_ping/blob/main/CHANGELOG.md).

## 0.8.0 - 2026-12-06

### Added

* Python 3.15 support.

### Changed

* Incremental ICMP checksum in the Rust core: the per-packet checksum is now updated in O(1) instead of a full buffer pass; encoding a 4096-byte probe is ~55x faster (276 ns → 6 ns).
* Removed unnecessary `#[inline(always)]` from large and cold Rust functions (`create_socket`, `encode_request`, `to_ip`, `to_sockaddr`, BPF filter helpers); LTO inlines what is profitable on its own.
* The reply drain loop in the Rust core now runs with the GIL released (`py.detach`), so the asyncio event loop is no longer stalled on bursts of replies.
* Pending probe futures now live in the Rust core: `send` accepts the future, and `recv`/`close` resolve it directly, removing the Python-side session registry and the per-reply dict crossing the Python/Rust boundary.
* `Ping.iter_rtt` no longer sleeps when the remaining interval is below the event loop timer resolution (~1 ms): sub-millisecond probe intervals (fping-like mode) now run at the probe rate instead of collapsing to ~1 ms.
* `PingSocket.ping` no longer normalizes IPv6 addresses through `clean_ip` before sending: the Rust core parses the address as given and derives the session id from the parsed bits, so any textual form of the same address works as is.
* Protocol availability is now re-checked when the socket creation fails with a transient error (`ENOBUFS`, BPF filter problems): only definitive refusals (permission denied, unsupported) are cached.
* The incremental encoding path now applies to DGRAM probes as well: only the sequence and timestamp are patched per packet, instead of rewriting the whole template and padding on every send.

### Removed

* Python 3.10 support.
* GLibc 2.17 builds.
* Python 3.9 macOS wheels.

### Infrastructure

* `run-dev` script to run commands inside the devcontainer.
* Rust 1.100.1
* PyO3 0.30.0
* cibuildwheel 4.3.5
* setuptools-rust 1.12
* setuptools 80.10
* Bump GitHub actions to actual versions
* ruff: enable `ASYNC`, `EXE`, `FLY`, `G`, `INT`, `LOG`, `PGH`, `RSE`, `SLOT`, `T10` lint checks
* ruff: enable `FA`, `FURB`, `INP`, `PERF`, `PTH`, `TC` lint checks
* ruff 0.17.6
* mypy 2.4.1
* Drop `internet-checksum` dependency (replaced by the incremental checksum implementation)

## 0.7.0 - 2026-01-13

### Added

* Datagram socket probe.
* `SelectionPolicy` to select preferred probe method.

### Changed

* Rust implemenation how handles request ids and sequence number internally.
* Deprecated typing declarations are removed.

### Removed

* Python 3.9 support.
* `accelerated` option. Now always enabled when possible.

### Infrastructure

* Rust 1.92

## 0.6.0 - 2025-10-13

### Added

* Python 3.14 support.
* `gufo-ping` command-line tool.

### Changed

* Optimized timeouts handling.
* Reduced allocations and optimized session storage.

### Infrastructure

* Use python:3.14-slim-trixie for devcontainer.
* codecov.io integration.
* Rust 1.90
* PyO3 0.26
* socket2 0.6
* Ruff 0.14.0
* Mypy 1.18.2
* Pytest 8.4.2
* IPython 9.6.0

## 0.5.1 - 2025-08-24

### Security

* CVE-2023-24816: Bump IPython version

### Infrastructure

* IPython 9.4.0
* ruff 0.11.2

### Removed

* Python 3.8 support

## 0.5.0 - 2025-03-12

### Added

* ARM64 binary wheels

### Infrastructure

* Rust 1.85.0
* Rust edition 2024

## 0.4.0 - 2025-01-29

### Added

* Python 3.13 support

### Fixed

* [#2][#2] BUG: Error setting DSCP/ToS field for IPv6 ICMP packets
* [#4][#4] BUG: Setting ttl fails for IPv6

### Removed

* Python 3.8 support

### Infrastructure

* Use Python 1.13 in devcontainer
* Use Ruff for formatting
* Rust 1.84.0
* PyO3 0.23
* mkdocs-material 9.5.44
* Ruff 0.7.2
* mypy 1.13.0
* pytest 8.3.3
* Coverage 7.6.4
* Bump GitHub actions

## 0.3.1 -- 2023-12-11

### Added

* Python 3.12 support.
* docs: Fancy front page

### Changed

* Use `manylinux_2_28` instead of `manylinux_2_24`.

### Infrastructure

* devcontainer: YAML formatting on save
* Rust 1.74.1
* devcontainer: Use Python 3.12
* byteorder 1.5
* pyo3 0.20

## 0.3.0 -- 2023-05-02

### Added

* Ping `src_addr` parameter to set source addresses of outgoing packets.

### Changed

* Ping's `ttl` and `tos` options are temporary ignored on IPv6
* docs: license.md renamed to LICENSE.md

### Infrastructure

* Adopt ruff
* Build Python 3.11 wheels for manylinux2014
* Rust 1.69
* PyO3 0.18
* socket2 0.5
* devcontainer: Move `settings` to `customizations.vscode.settings`

## 0.2.4 - 2022-12-27

### Fixed

* Handle "No route to network/host" situation correctly

### Infrastructure

* Use `actions/checkout@v4`
* Use `actions/cache@v4`
* Project structure tests
* CI workflows tests
* Rust 1.66.0

## 0.2.3 - 2022-11-17

### Added

* Python 3.11 compatibility
* `py.typed` file for PEP-561 compatibility
* Add CITATION.cff

### Changed

* Reworked wheels builder
* Move CHANGELOG.md to the project root
* Rename `_fast.py` to `_fast.pyi`

### Infrastructure

* Rust 1.65.0
* PyO3 0.17
* setuptools-rust 1.5.2
* mkdocs-material 0.8.5
* Unify Rust setup for Dockerfile and GitHub CI
* Use Python 3.11 in Devcontainer

## 0.2.2 - 2022-05-16

### Infrastructure

* Rollback to `manylinux2014` for RHEL7 compatibility.
* PyO3 0.16.4

## 0.2.1 - 2022-04-15

### Added

* `__version__` attribute.

## 0.2.0 - 2022-04-14

### Added

* examples/bench-flood.py script.

### Changed

* Optimized buffer handling (~10% speedup).
* Apply BPF filter to raw socket to reduce context switches (Linux).

### Infrastructure

* Switch to Rust 1.60.0.

## 0.1.0 - 2022-04-11

### Added

* Initial release.

[#2]: https://github.com/gufolabs/gufo_ping/issues/2
[#4]: https://github.com/gufolabs/gufo_ping/issues/4