# ---------------------------------------------------------------------
# Gufo Ping: Test Ping
# ---------------------------------------------------------------------
# Copyright (C) 2022-26, Gufo Labs
# ---------------------------------------------------------------------

# Python modules
import asyncio
import gc
import os
from collections.abc import Iterable
from typing import Any

# Third-party modules
import pytest

# Gufo Labs modules
from gufo.ping import Ping

from .util import as_str, caps


@pytest.mark.parametrize(
    ("address", "expected"), [("127.0.0.1", 4), ("::1", 6)]
)
def test_get_afi(address: str, expected: int) -> None:
    afi = Ping._get_afi(address)
    assert afi == expected


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
@pytest.mark.parametrize(
    ("address", "expected"),
    [
        # IPv4
        ("127.0.0.1", True),  # Loopback, always available
        ("192.0.2.1", False),  # RFC-5737 test range, should fail
    ],
)
def test_ping(address: str, expected: bool) -> None:
    ping = Ping()
    rtt = asyncio.run(ping.ping(address))
    if expected:
        assert isinstance(rtt, float)
        assert rtt > 0.0
    else:
        assert rtt is None


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
@pytest.mark.parametrize(
    ("address", "expected"),
    [
        # IPv4
        ("127.0.0.1", True),  # Loopback, always available
        ("192.0.2.1", False),  # RFC-5737 test range, should fail
    ],
)
def test_iter_rtt(address: str, expected: bool) -> None:
    async def inner() -> list[float | None]:
        return [rtt async for rtt in ping.iter_rtt(address, count=N_PROBES)]

    N_PROBES = 5
    ping = Ping()
    res = asyncio.run(inner())
    assert len(res) == N_PROBES
    if expected:
        nr = sum(1 for rtt in res if rtt is not None)
        assert nr == N_PROBES
    else:
        nr = sum(1 for rtt in res if rtt is None)
        assert nr == N_PROBES


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
def test_iter_rtt_no_interval() -> None:
    """Probes back to back, without interval pacing."""

    async def inner() -> list[float | None]:
        return [
            rtt
            async for rtt in Ping().iter_rtt(
                "127.0.0.1", interval=None, count=2
            )
        ]

    res = asyncio.run(inner())
    assert len(res) == 2
    assert all(rtt is not None for rtt in res)


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
def test_socket_cache() -> None:
    """The socket is reused for the address family."""

    async def inner() -> None:
        ping = Ping()
        # The first probe creates the socket, the second one
        # reuses it.
        assert await ping.ping("127.0.0.1") is not None
        assert await ping.ping("127.0.0.1") is not None
        ping.close()

    asyncio.run(inner())


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
def test_close() -> None:
    async def inner() -> None:
        ping = Ping(size=64, timeout=1)
        await ping.ping("127.0.0.1")
        ping.close()
        # Double close is a no-op
        ping.close()

    asyncio.run(inner())


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
def test_context_manager() -> None:
    async def inner() -> None:
        async with Ping(size=64, timeout=1) as ping:
            assert await ping.ping("127.0.0.1") is not None

    asyncio.run(inner())


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
def test_drop_releases_sockets() -> None:
    """The socket is closed when the last client reference drops."""

    async def inner() -> None:
        ping = Ping(size=64, timeout=1)
        await ping.ping("127.0.0.1")
        fd = ping._Ping__sockets[4]._PingSocket__sock_fd
        del ping
        gc.collect()
        with pytest.raises(OSError):
            os.fstat(fd)

    asyncio.run(inner())


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
@pytest.mark.parametrize("addr", caps.loopbacks)
@pytest.mark.parametrize(
    ("cfg", "expected"),
    [
        # ttl
        ({"ttl": -1}, False),
        ({"ttl": 0}, False),
        ({"ttl": 1}, True),
        ({"ttl": 64}, True),
        ({"ttl": 255}, True),
        ({"ttl": 256}, False),
        # tos
        ({"tos": -1}, False),
        ({"tos": 0}, True),
        ({"tos": 1}, True),
        ({"tos": 64}, True),
        ({"tos": 255}, True),
        ({"tos": 256}, False),
        # send_buffer_size
        ({"send_buffer_size": 1048576}, True),
        # recv_buffer_size
        ({"recv_buffer_size": 1048576}, True),
        # coarse
        ({"coarse": True}, True),
        ({"coarse": False}, True),
    ],
    ids=as_str,
)
def test_valid_ping_settings(
    addr: str, cfg: dict[str, Any], expected: bool
) -> None:
    if expected:
        asyncio.run(Ping(**cfg).ping(addr))
    else:
        with pytest.raises(ValueError):
            asyncio.run(Ping(**cfg).ping(addr))


@pytest.mark.parametrize(
    ("src_addr", "expected"),
    [
        (None, {}),
        ("127.0.0.1", {4: "127.0.0.1"}),
        ("::1", {6: "::1"}),
        ((), {}),
        ([], {}),
        (("127.0.0.1", "::1"), {4: "127.0.0.1", 6: "::1"}),
        (["127.0.0.1", "::1"], {4: "127.0.0.1", 6: "::1"}),
        (("::1", "127.0.0.1"), {4: "127.0.0.1", 6: "::1"}),
        (("127.0.0.1", "127.0.0.2"), {4: "127.0.0.1"}),
        (("127.0.0.2", "127.0.0.1", "::1", "::2"), {4: "127.0.0.2", 6: "::1"}),
    ],
    ids=as_str,
)
def test_src_addr(
    src_addr: str | Iterable[str] | None, expected: dict[int, str]
) -> None:
    assert Ping._get_src_addr(src_addr) == expected


@pytest.mark.skipif(caps.is_denied, reason="Permission denied")
@pytest.mark.parametrize("addr", caps.loopbacks)
def test_src_ping(addr: str) -> None:
    ping = Ping(src_addr=addr)
    rtt = asyncio.run(ping.ping(addr))
    assert isinstance(rtt, float)
    assert rtt > 0.0
