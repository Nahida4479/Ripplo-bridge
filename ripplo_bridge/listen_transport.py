import itertools
import os
import socket
import socketserver
import struct
import threading
from typing import Any

from zeroconf import ServiceInfo, Zeroconf

from transport import OnPacket, Transport


def _read(sock: Any, n: int) -> bytes:
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError
        buf += chunk
    return buf


LINK_HELLO, PING, PONG, APP = 1, 2, 3, 20
HEADER = 36
MAX_PACKET = 65536


def _packet(kind: int, payload: bytes) -> bytes:
    return bytes([1, kind, 8, 0]) + os.urandom(16) + bytes(16) + payload


def _frame(data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + data


class ListenTransport(Transport):
    def __init__(self, host: str, port: int) -> None:
        self._addr = (host, port)
        self._clients: set[Any] = set()
        self._lock = threading.Lock()
        self._ids = itertools.count()
        self._tag = os.urandom(16)
        self._zc: Zeroconf | None = None

    def start(self, on_packet: OnPacket) -> None:
        outer = self

        class Handler(socketserver.BaseRequestHandler):
            def handle(self) -> None:
                with outer._lock:
                    outer._clients.add(self.request)
                peer = f"{self.client_address[0]}:{self.client_address[1]}"
                try:
                    self.request.sendall(
                        _frame(_packet(LINK_HELLO, outer._tag)) + _frame(_packet(APP, b'{"t":"bridge"}'))
                    )
                    while True:
                        (n,) = struct.unpack(">I", _read(self.request, 4))
                        if n < HEADER or n > MAX_PACKET:
                            break
                        data = _read(self.request, n)
                        kind = data[1] if data[0] == 1 else 0
                        if kind == PING:
                            self.request.sendall(_frame(_packet(PONG, data[HEADER:HEADER + 16])))
                        elif kind not in (LINK_HELLO, PONG, APP):
                            on_packet(data, {"fromId": peer, "id": next(outer._ids)})
                except (ConnectionError, OSError):
                    pass
                finally:
                    with outer._lock:
                        outer._clients.discard(self.request)

        socketserver.ThreadingTCPServer.allow_reuse_address = True
        socketserver.ThreadingTCPServer.daemon_threads = True
        self._server = socketserver.ThreadingTCPServer(self._addr, Handler)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        self._advertise()

    def _advertise(self) -> None:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect(("10.255.255.255", 1))
            ip = probe.getsockname()[0]
        except OSError:
            ip = "127.0.0.1"
        finally:
            probe.close()
        name = "ripplo-" + self._tag.hex()[:8]
        info = ServiceInfo(
            "_ripplo._tcp.local.",
            f"{name}._ripplo._tcp.local.",
            addresses=[socket.inet_aton(ip)],
            port=self._addr[1],
            properties={"nt": self._tag.hex()},
        )
        self._zc = Zeroconf()
        self._zc.register_service(info)

    def send(self, data: bytes) -> None:
        frame = _frame(data)
        with self._lock:
            for c in list(self._clients):
                try:
                    c.sendall(frame)
                except OSError:
                    self._clients.discard(c)

    def stop(self) -> None:
        if self._zc:
            self._zc.close()
        self._server.shutdown()
        self._server.server_close()

    def local_id(self) -> str:
        return "local"
