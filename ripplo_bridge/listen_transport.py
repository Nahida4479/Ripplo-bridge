import itertools
import socketserver
import struct
import threading
from typing import Any

from transport import OnPacket, Transport


def _read(sock: Any, n: int) -> bytes:
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError
        buf += chunk
    return buf


class ListenTransport(Transport):
    def __init__(self, host: str, port: int) -> None:
        self._addr = (host, port)
        self._clients: set[Any] = set()
        self._lock = threading.Lock()
        self._ids = itertools.count()

    def start(self, on_packet: OnPacket) -> None:
        outer = self

        class Handler(socketserver.BaseRequestHandler):
            def handle(self) -> None:
                with outer._lock:
                    outer._clients.add(self.request)
                peer = f"{self.client_address[0]}:{self.client_address[1]}"
                try:
                    while True:
                        (n,) = struct.unpack(">H", _read(self.request, 2))
                        on_packet(_read(self.request, n), {"fromId": peer, "id": next(outer._ids)})
                except (ConnectionError, OSError):
                    pass
                finally:
                    with outer._lock:
                        outer._clients.discard(self.request)

        socketserver.ThreadingTCPServer.allow_reuse_address = True
        socketserver.ThreadingTCPServer.daemon_threads = True
        self._server = socketserver.ThreadingTCPServer(self._addr, Handler)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def send(self, data: bytes) -> None:
        frame = struct.pack(">H", len(data)) + data
        with self._lock:
            for c in list(self._clients):
                try:
                    c.sendall(frame)
                except OSError:
                    self._clients.discard(c)

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()

    def local_id(self) -> str:
        return "local"
