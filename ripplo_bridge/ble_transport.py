from typing import Optional

from meshtastic.ble_interface import BLEInterface

from transport import OnPacket, Transport


class BleTransport(Transport):
    def __init__(self, address: Optional[str]) -> None:
        self._address = address

    def start(self, on_packet: OnPacket) -> None:
        self.interface = BLEInterface(address=self._address or None)
        self._subscribe(on_packet)

    def send(self, data: bytes) -> None:
        self.interface.sendData(data, portNum=256)

    def stop(self) -> None:
        self._unsubscribe()
        self.interface.close()
