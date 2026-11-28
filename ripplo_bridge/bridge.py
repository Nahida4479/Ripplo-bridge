import sys
import time
from collections import deque
from typing import Callable

import config
from transport import Transport

MAX_SEEN = 1000


class Bridge:
    def __init__(self, transport: Transport, on_peer_data: Callable[[bytes], None]) -> None:
        self.transport = transport
        self.on_peer_data = on_peer_data
        self._order: deque[tuple[str, int]] = deque()
        self._seen: set[tuple[str, int]] = set()
        self._local_id = ""

    def start(self) -> None:
        self.transport.start(self._on_packet)
        self._local_id = self.transport.local_id()

    def stop(self) -> None:
        self.transport.stop()

    def send_from_peer(self, data: bytes) -> None:
        self.transport.send(data)

    def _on_packet(self, payload: bytes, packet: dict) -> None:
        key = (packet.get("fromId"), packet.get("id"))
        if key[0] == self._local_id or key in self._seen:
            return
        if len(self._order) >= MAX_SEEN:
            self._seen.discard(self._order.popleft())
        self._order.append(key)
        self._seen.add(key)
        self.on_peer_data(payload)


def main() -> None:
    node: Bridge | None = None
    server = Bridge(config.create_transport("listen"), lambda p: forward(p, node))
    server.start()
    print(f"Listening on {config.LISTEN_HOST}:{config.LISTEN_PORT}", flush=True)
    errors = []
    for name in config.candidates():
        try:
            node = Bridge(config.create_transport(name), lambda p: forward(p, server))
            node.start()
            print(f"Meshtastic node connected via {name}", flush=True)
            break
        except (Exception, SystemExit) as e:
            node = None
            errors.append(f"{name}: {e}")
    if node is None:
        print("No Meshtastic node, running without it:\n" + "\n".join(errors), flush=True)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        server.stop()
        if node:
            node.stop()


def forward(payload: bytes, other: "Bridge | None") -> None:
    print(payload.hex(), flush=True)
    if other:
        other.send_from_peer(payload)


if __name__ == "__main__":
    main()
