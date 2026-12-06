# ---------------------------------------------------------------------
# Gufo Ping: Ping implementation
# ---------------------------------------------------------------------
# Copyright (C) 2022-26, Gufo Labs
# ---------------------------------------------------------------------

"""Ping client implementation."""

# Python modules
import asyncio
from collections.abc import AsyncIterable, Iterable
from time import perf_counter

# Gufo Labs modules
from .socket import IPv4, IPv6, PingSocket, SelectionPolicy

# The asyncio event loop timer resolution is ~1 ms:
# sub-millisecond sleeps wake up with a ~1 ms delay anyway,
# so do not sleep at all when the remainder is below it.
SLEEP_THRESHOLD = 1e-3


class Ping:
    """
    High-performance asyncronous ICMPv4/ICMPv6 ping client.

    Args:
        policy: Probe selection policy.
        size: Set outgoing packet's size, including IP header.
        src_addr: Set source address for outgoing packets.
            Depends upon address family. May be one of:
            * None - detect source address automatically.
            * str - containing source address for one address family.
            * Iterable of strings, containing multiple addresses
                which to be distributed among the address families.
                First address for given address family will be used.
        ttl: Set outgoing packet's TTL.
            Use OS defaults when empty.

            !!! warning

                This option is ignored on IPv6 socket due to
                issue [#4](https://github.com/gufolabs/gufo_ping/issues/4)
        tos: Set DSCP/TOS/TCLASS field to outgoing packets.
            Use OS defaults when empty.

            !!! warning

                This option is ignored on IPv6 socket due to
                issue [#2](https://github.com/gufolabs/gufo_ping/issues/2)
        timeout: Default timeout in seconds.
        send_buffer_size: Send buffer size.
            Use OS defaults when empty.
        recv_buffer_size: Receive buffer size.
            Use OS defaults when empty.
        coarse: Use CLOCK_MONOTONIC_COARSE when set,
            fall back to CLOCK_MONOTONIC otherwise.

    Note:
        Opening the Raw Socket may require super-user priveleges
        or additional permissions. Refer to the operation system's
        documentation for details.

    Note:
        The client keeps one socket open per address family.
        Use the client as an async context manager, or call
        `close()`, to release the sockets and their file
        descriptors.

    Example:
        Ping single packet.

        ``` py
        from gufo.ping import Ping

        async def ping(address):
            p = Ping()
            rtt = await p.ping(address)
            print(rtt)
        ```

        Ping multiple packets.

        ``` py
        from gufo.ping import Ping

        async def ping(address):
            p = Ping()
            async for rtt in p.iter_rtt(address):
                print(rtt)
        ```
    """

    def __init__(
        self,
        policy: SelectionPolicy = SelectionPolicy.RAW,
        size: int = 64,
        src_addr: str | Iterable[str] | None = None,
        ttl: int | None = None,
        tos: int | None = None,
        timeout: float = 1.0,
        send_buffer_size: int | None = None,
        recv_buffer_size: int | None = None,
        coarse: bool = False,
    ) -> None:
        self.__policy = policy
        self.__size = size
        self.__src_addr = self._get_src_addr(src_addr)
        self.__ttl = ttl
        self.__tos = tos
        self.__timeout = timeout
        self.__send_buffer_size = send_buffer_size
        self.__recv_buffer_size = recv_buffer_size
        self.__coarse = coarse
        self.__sockets: dict[int, PingSocket] = {}

    @staticmethod
    def _get_afi(address: str) -> int:
        """
        Get address family (AFI) for a given address.

        Args:
            address: Address to ping.

        Returns:
            * `4` for IPv4
            * `6` for IPv6
        """
        if ":" in address:
            return IPv6
        return IPv4

    @staticmethod
    def _get_src_addr(addr: str | Iterable[str] | None) -> dict[int, str]:
        """
        Parse source addresses.

        Parse source addresses and distribute them around address families.

        Args:
            addr: One of:
                * None - detect source address automatically.
                * str - containing source address for one address family.
                * Iterable of strings, containing multiple addresses
                    which to be distributed among the address families.
                    First address for given address family will be used.

        Returns:
            Dict of `address family` -> `source address`.
        """
        if not addr:
            return {}
        if isinstance(addr, str):
            return {Ping._get_afi(addr): addr}
        r: dict[int, str] = {}
        for a in addr:
            afi = Ping._get_afi(a)
            if afi not in r:
                r[afi] = a
        return r

    def __get_socket(self, address: str) -> PingSocket:
        """
        Get PingSocket instace.

        Get ping socket instance for specified address.
        Initialize when necessary.

        Args:
            address: Address to ping

        Returns:
            Initialized socket instance
        """
        afi = self._get_afi(address)
        sock = self.__sockets.get(afi)
        if not sock:
            sock = PingSocket(
                afi=afi,
                policy=self.__policy,
                size=self.__size,
                src_addr=self.__src_addr.get(afi),
                ttl=self.__ttl,
                tos=self.__tos,
                timeout=self.__timeout,
                send_buffer_size=self.__send_buffer_size,
                recv_buffer_size=self.__recv_buffer_size,
                coarse=self.__coarse,
            )
            self.__sockets[afi] = sock
        return sock

    async def ping(
        self,
        addr: str,
        size: int | None = None,
    ) -> float | None:
        """
        Do ping probe.

        Send ICMP echo request to the given address and await
        for response or timeout.

        Args:
            addr: IPv4/IPv6 address to ping.
            size: Packet's size, including IP headers. Use PingSocket
                intialized defaults, when empty.

        Returns:
            * Round-trip time in seconds (as float) if success.
            * None - if failed or timed out.
        """
        sock = self.__get_socket(addr)
        return await sock.ping(addr, size=size)

    async def iter_rtt(
        self,
        addr: str,
        *,
        size: int | None = None,
        interval: float | None = 1.0,
        count: int | None = None,
    ) -> AsyncIterable[float | None]:
        """
        Do the serie of ping probes.

        Send echo request every `interval` seconds,
        await and yield the result.

        Args:
            addr: Address to ping.
            size: Packets' size, including IP headers. Use PingSocket
                intialized defaults, when empty.
            interval: Interval between requests, in seconds.
            count: Stop after `count` requests, if set. Do not stop
                otherwise.

        Returns:
            Yields for each attempt:

            * Round-trip time in seconds (as float) if success.
            * None - if failed or timed out.

        """
        sock = self.__get_socket(addr)
        t0 = 0.0
        n = 0
        while True:
            if interval:
                t0 = perf_counter()
            yield await sock.ping(addr, size=size)
            if interval:
                dt = perf_counter() - t0
                delay = interval - dt
                # Sleeping for the event loop timer resolution
                # (~1 ms) would exceed the interval, so skip the
                # sleep when the remainder is below the threshold.
                if delay > SLEEP_THRESHOLD:
                    await asyncio.sleep(delay)
            n += 1
            if count and n >= count:
                break

    def close(self) -> None:
        """
        Close all ping sockets and release the resources.

        Safe to call multiple times and from a synchronous context.
        """
        for sock in self.__sockets.values():
            sock.close()
        self.__sockets.clear()

    async def __aenter__(self) -> "Ping":
        """Enter the async context, returning the client."""
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        """Exit the async context, closing all sockets."""
        self.close()
