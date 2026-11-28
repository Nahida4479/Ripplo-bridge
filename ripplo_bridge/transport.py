from abc import ABC, abstractmethod
from typing import Any, Callable, Optional

from pubsub import pub

OnPacket = Callable[[bytes, dict], None]


class Transport(ABC):
    interface: Any = None
    _on_packet: Optional[OnPacket] = None

    @abstractmethod
    def start(self, on_packet: OnPacket) -> None: ...

    @abstractmethod
    def send(self, data: bytes) -> None: ...

    @abstractmethod
    def stop(self) -> None: ...

    def local_id(self) -> str:
        return self.interface.getMyNodeInfo()["user"]["id"]

    def _subscribe(self, on_packet: OnPacket) -> None:
        self._on_packet = on_packet
        pub.subscribe(self._receive, "meshtastic.receive")

    def _unsubscribe(self) -> None:
        pub.unsubscribe(self._receive, "meshtastic.receive")

    def _receive(self, packet: dict, interface: Any) -> None:
        if interface is not self.interface or self._on_packet is None:
            return
        decoded = packet.get("decoded", {})
        if decoded.get("portnum") == "PRIVATE_APP":
            self._on_packet(decoded["payload"], packet)
