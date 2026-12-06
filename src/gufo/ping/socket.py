# ---------------------------------------------------------------------
# Gufo Ping: PingSocket implementation
# ---------------------------------------------------------------------
# Copyright (C) 2022-26, Gufo Labs
# ---------------------------------------------------------------------

"""
PingSocket implementation.

Attributes:
    IPv4: IPv4 address family.
    IPv6: IPv6 address family.
"""

# Python modules
import weakref
from asyncio import Future, TimerHandle, get_running_loop
from contextlib import suppress
from enum import IntEnum
from typing import TYPE_CHECKING, cast

# Gufo Labs modules
from ._fast import (
    PS_DGRAM,
    PS_DGRAM_RAW,
    PS_IPV4,
    PS_IPV6,
    PS_RAW,
    PS_RAW_DGRAM,
    SocketWrapper,
)

if TYPE_CHECKING:
    # Gufo Labs modules
    from .proto import SocketProto

NS = 1_000_000_000.0
IPv4 = 4
IPv6 = 6
MAX_TTL = 255
MAX_TOS = 255

POLICY_SHIFT = {IPv4: PS_IPV4, IPv6: PS_IPV6}


def _reader_cb(ref: "weakref.ref[PingSocket]") -> None:
    """
    Dispatch a read event to the socket.

    Event loop callback, registered with a weak reference to the
    socket, so the loop does not keep the socket alive and the
    underlying file descriptor is released on garbage collection.

    Args:
        ref: Weak reference to the PingSocket instance.
    """
    sock = ref()
    if sock is not None:
        sock._on_read()


def _timeout_cb(ref: "weakref.ref[PingSocket]") -> None:
    """
    Fire the timeout checker of the socket.

    Event loop callback, registered with a weak reference to the
    socket, so a pending timeout does not keep the socket alive.

    Args:
        ref: Weak reference to the PingSocket instance.
    """
    sock = ref()
    if sock is not None:
        sock._check_timeouts()


class SelectionPolicy(IntEnum):
    """
    Probe selection policy.

    Allows automatical selection between implementations:

    * `RAW` - Raw sockets, requires root user (POSIX platforms)
        or CAP_NET_RAW capability (Linux).
    * `DGRAM` - ICMP datagram socket (Linux only). Requires
        `net.ipv4.ping_group_range` to contain process' group.

    Attributes:
        RAW: Use RAW only.
        RAW_DGRAM: Try RAW, fallback to DGRAM.
        DGRAM_RAW: Try DGRAM, fallback to RAW.
        DGRAM: Use DGRAM only.
    """

    RAW = PS_RAW
    RAW_DGRAM = PS_RAW_DGRAM
    DGRAM_RAW = PS_DGRAM_RAW
    DGRAM = PS_DGRAM


class PingSocket:
    """
    Python API to Gufo Ping internals.

    Python-side ICMP requests/reply dispatcher for the given address family.
    Wraps Rust socket implementation.

    Args:
        afi: Address Family. Either IPv4 or IPv6.
        policy: Probe selection policy.
        size: Set outgoing packet's size, including IP header.
        src_addr: Optional source address of outgoing packets.
        ttl: Set outgoing packet's TTL.
            Use OS defaults when empty.
        tos: Set DSCP/TOS field to outgoing packets.
            Use OS defaults when empty.
        timeout: Default timeout in seconds.
        send_buffer_size: Send buffer size.
            Use OS defaults when empty.
        recv_buffer_size: Receive buffer size.
            Use OS defaults when empty.
        coarse: Use CLOCK_MONOTONIC_COARSE when set,
            fall back to CLOCK_MONOTONIC otherwise.
    """

    VALID_AFI = (IPv4, IPv6)

    def __init__(
        self,
        afi: int = IPv4,
        policy: SelectionPolicy = SelectionPolicy.RAW,
        size: int = 64,
        src_addr: str | None = None,
        ttl: int | None = None,
        tos: int | None = None,
        timeout: float = 1.0,
        send_buffer_size: int | None = None,
        recv_buffer_size: int | None = None,
        coarse: bool = False,
    ) -> None:
        if afi not in self.VALID_AFI:
            msg = f"afi must be {IPv4} or {IPv6}"
            raise ValueError(msg)
        # Check settings
        if ttl is not None and (ttl < 1 or ttl > MAX_TTL):
            msg = f"ttl must be in 0..{MAX_TTL} range"
            raise ValueError(msg)
        if tos is not None and (tos < 0 or tos > MAX_TOS):
            msg = f"tos must be in 0..{MAX_TOS} range"
            raise ValueError(msg)
        self.__size = size
        # Calculate effective policy
        selection_policy = POLICY_SHIFT[afi] + policy.value
        # Create and initialize wrapped socket
        self.__sock: SocketProto | None = cast(
            "SocketProto",
            SocketWrapper(selection_policy, int(timeout * NS), coarse),
        )
        if src_addr:
            self.__sock.bind(src_addr)
        if ttl is not None:
            if afi == IPv4:
                self.__sock.set_ttl(ttl)
            elif afi == IPv6:
                self.__sock.set_unicast_hops(ttl)
        if tos is not None:
            if afi == IPv4:
                self.__sock.set_tos(tos)
            elif afi == IPv6:
                self.__sock.set_tclass(tos)
        if send_buffer_size is not None:
            self.__sock.set_send_buffer_size(send_buffer_size)
        if recv_buffer_size is not None:
            self.__sock.set_recv_buffer_size(recv_buffer_size)
        self.__sock_fd = self.__sock.get_fd()
        #  session id -> future
        self.__sessions: dict[int, Future[float | None]] = {}
        self._timeout_handler: TimerHandle | None = None
        self.__timeout = timeout
        self._closed = False
        # Register the read callback with a weak reference to self,
        # so the event loop does not keep this socket alive. Keep
        # the loop reference to unhook the reader on close.
        self.__loop = get_running_loop()
        self.__ref = weakref.ref(self)
        self.__loop.add_reader(self.__sock_fd, _reader_cb, self.__ref)

    def __del__(self) -> None:
        """
        Perform cleanup on delete.

        Best-effort fallback for unreleased sockets. The event loop
        holds only a weak reference, so this runs when the last
        external reference is dropped. Prefer `close()`, or the
        async context manager, for deterministic cleanup.
        """
        # A partially initialized object may miss the attributes
        with suppress(AttributeError, OSError, ValueError):
            self.close()

    def close(self) -> None:
        """
        Close the socket and release all associated resources.

        Removes the read callback from the event loop, cancels the
        pending timeout checker, resolves awaiting probes as losses
        and releases the wrapped socket, closing the file descriptor.

        Safe to call multiple times and from a synchronous context.
        """
        if self._closed:
            return
        self._closed = True
        if self._timeout_handler is not None:
            self._timeout_handler.cancel()
            self._timeout_handler = None
        with suppress(RuntimeError):
            # Resolve awaiting probes as losses. RuntimeError is
            # suppressed when the event loop is already closed.
            for fut in self.__sessions.values():
                if not fut.done():
                    fut.set_result(None)
        self.__sessions.clear()
        with suppress(OSError, ValueError):
            self.__loop.remove_reader(self.__sock_fd)
        # Release the Rust socket to close the file descriptor
        self.__sock = None

    async def __aenter__(self) -> "PingSocket":
        """Enter the async context, returning the socket."""
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        """Exit the async context, closing the socket."""
        self.close()

    def clean_ip(self, addr: str) -> str:
        """
        Normalize IP address to a stable form.

        Args:
            addr: IP address

        Returns:
            Normalized address

        Raises:
            RuntimeError: If the socket is closed.
        """
        sock = self.__sock
        if sock is None:
            msg = "socket is closed"
            raise RuntimeError(msg)
        return sock.clean_ip(addr)

    async def ping(
        self,
        addr: str,
        size: int | None = None,
    ) -> float | None:
        """
        Send ICMP echo request and await for result.

        Args:
            addr: Socket to ping.
            size: Packet size in bytes, including IP header.

        Raises:
            RuntimeError: If the socket is closed.
        """
        sock = self.__sock
        if sock is None:
            msg = "socket is closed"
            raise RuntimeError(msg)
        if ":" in addr:
            # Convert IPv6 address to compact form
            addr = sock.clean_ip(addr)
        # Build and send the packet
        try:
            sid = sock.send(addr, size or self.__size)
        except OSError:
            # Some kernels raise OSError (Network Unreachable)
            # when cannot find the route. Treat them as losses.
            return None
        # Install future in the sessions
        fut: Future[float | None] = get_running_loop().create_future()
        self.__sessions[sid] = fut
        # Trigger timeout handler when necessary
        if not self._timeout_handler:
            self._start_timeout_checker()
        # Await response or timeout. set by _on_read
        return await fut

    def _on_read(self) -> None:
        """Handle socket read event."""
        sock = self.__sock
        if sock is None:
            return
        # Get bulk read info from Rust side
        seen = sock.recv()
        if seen is None:
            return
        # seen is the dict of sid -> rtt
        for sid, rtt in seen.items():
            # Find and pop the future in single call
            fut = self.__sessions.pop(sid, None)
            if fut:
                # Pass rtt to the future, unblock await in `ping`
                fut.set_result(float(rtt) / NS if rtt else None)

    def _check_timeouts(self) -> None:
        """Check for pending timeouts."""
        self._timeout_handler = None
        self._on_read()
        if self.__sessions:
            self._start_timeout_checker()

    def _start_timeout_checker(self) -> None:
        """Install timeout checker."""
        # A weak reference, so a pending timeout does not keep the
        # socket (and its file descriptor) alive.
        self._timeout_handler = get_running_loop().call_later(
            self.__timeout, _timeout_cb, self.__ref
        )
