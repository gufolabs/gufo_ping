# ---------------------------------------------------------------------
# Gufo Ping: PingSocket test
# ---------------------------------------------------------------------
# Copyright (C) 2022-26, Gufo Labs
# ---------------------------------------------------------------------

# Python modules
import asyncio
import gc
import os
import types
import weakref

# Third-party modules
import pytest

# Gufo Labs modules
from gufo.ping.socket import PingSocket, _reader_cb, _timeout_cb

from .util import caps


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
@pytest.mark.parametrize(
    ("afi", "expected"), [(1, False), (4, True), (6, True)]
)
def test_afi(afi: int, expected: bool) -> None:
    async def inner_fail() -> None:
        with pytest.raises(ValueError):
            PingSocket(afi=afi)

    async def inner_ok() -> None:
        PingSocket(afi=afi)

    asyncio.run(inner_ok() if expected else inner_fail())


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
def test_close() -> None:
    async def inner() -> None:
        s = PingSocket(afi=4)
        s.close()
        with pytest.raises(RuntimeError):
            s.clean_ip("127.0.0.1")
        # Double close is a no-op
        s.close()

    asyncio.run(inner())


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
def test_context_manager() -> None:
    async def inner() -> None:
        async with PingSocket(afi=4) as s:
            assert s.clean_ip("127.0.0.1") == "127.0.0.1"
        with pytest.raises(RuntimeError):
            s.clean_ip("127.0.0.1")

    asyncio.run(inner())


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
def test_drop_releases_socket() -> None:
    """The file descriptor is closed when the last reference drops."""

    async def inner() -> None:
        s = PingSocket(afi=4)
        fd = s._PingSocket__sock_fd
        del s
        gc.collect()
        with pytest.raises(OSError):
            os.fstat(fd)

    asyncio.run(inner())


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
def test_empty_read() -> None:
    async def inner() -> None:
        s = PingSocket(afi=4)
        r = s._on_read()
        assert r is None

    asyncio.run(inner())


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
def test_closed_socket() -> None:
    """Guards on closed sockets and callbacks with stale references."""

    async def inner() -> None:
        s = PingSocket(afi=4)
        s.close()
        # Ping on a closed socket
        with pytest.raises(RuntimeError):
            await s.ping("127.0.0.1")
        # Callbacks and timeout checker with closed socket
        _reader_cb(weakref.ref(s))
        _timeout_cb(weakref.ref(s))
        s._on_read()
        s._check_timeouts()
        # Double close is a no-op
        s.close()

    asyncio.run(inner())


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
def test_default_ttl_tos() -> None:
    """The constructor accepts empty TTL and TOS."""

    async def inner() -> None:
        s = PingSocket(afi=4, ttl=None, tos=None)
        assert s.clean_ip("127.0.0.1") == "127.0.0.1"
        s.close()

    asyncio.run(inner())


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
def test_ttl_tos() -> None:
    """The constructor applies TTL and TOS to the socket."""

    async def inner() -> None:
        s = PingSocket(afi=4, ttl=64, tos=10)
        assert s.clean_ip("127.0.0.1") == "127.0.0.1"
        s.close()

    asyncio.run(inner())


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
def test_dead_ref_callbacks() -> None:
    """Callbacks with a dead weak reference are safe no-ops."""

    async def inner() -> None:
        s = PingSocket(afi=4)
        w = weakref.ref(s)
        s.close()
        del s
        gc.collect()
        assert w() is None
        _reader_cb(w)
        _timeout_cb(w)

    asyncio.run(inner())


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
def test_concurrent_ping() -> None:
    """A second probe does not reschedule the timeout checker."""

    async def inner() -> None:
        s = PingSocket(afi=4)
        # The first probe installs the timeout checker, the
        # second one finds it already scheduled.
        p1 = asyncio.create_task(s.ping("127.0.0.1"))
        p2 = asyncio.create_task(s.ping("127.0.0.1"))
        r1, r2 = await asyncio.gather(p1, p2)
        assert r1 is not None
        assert r2 is not None
        s.close()

    asyncio.run(inner())


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
def test_close_without_socket() -> None:
    """Close is safe when the wrapped socket is already gone."""

    async def inner() -> None:
        s = PingSocket(afi=4)
        s._PingSocket__sock = None  # type: ignore[attr-defined]
        s.close()

    asyncio.run(inner())


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
def test_callbacks() -> None:
    """Event loop callbacks and the timeout checker on a live socket."""

    async def inner() -> None:
        s = PingSocket(afi=4)
        ref = weakref.ref(s)
        # Read callback on a live socket
        _reader_cb(ref)
        # Timeout checker: no pending sessions
        _timeout_cb(ref)
        assert s._timeout_handler is None
        # The checker reschedules, if sessions are still awaiting
        stub = types.SimpleNamespace(recv=lambda: 1, close=lambda: None)
        s._PingSocket__sock = stub  # type: ignore[attr-defined]
        _timeout_cb(ref)
        assert s._timeout_handler is not None
        s.close()

    asyncio.run(inner())


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
@pytest.mark.parametrize(
    ("afi", "addr", "expected"),
    [
        #  IPv4
        (4, "127.0.0.1", "127.0.0.1"),
        (4, "127.0.1", None),
        (4, "127.0.0.01", None),
        # IPv6
        (6, "::1", "::1"),
        (6, "0::1", "::1"),
    ],
)
def test_clean_ip(afi: int, addr: str, expected: str) -> None:
    async def inner_ok() -> None:
        s = PingSocket(afi=afi)
        assert s.clean_ip(addr) == expected

    async def inner_fail() -> None:
        s = PingSocket(afi=afi)
        with pytest.raises(ValueError):
            s.clean_ip(addr)

    asyncio.run(inner_ok() if expected else inner_fail())
