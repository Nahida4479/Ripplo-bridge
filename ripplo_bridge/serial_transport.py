from typing import Optional

from meshtastic.serial_interface import SerialInterface

from transport import OnPacket, Transport


class SerialTransport(Transport):
    def __init__(self, dev_path: Optional[str]) -> None:
        self._dev_path = dev_path

    def start(self, on_packet: OnPacket) -> None:
        self.interface = SerialInterface(devPath=self._dev_path)
        self._subscribe(on_packet)

    def send(self, data: bytes) -> None:
        self.interface.sendData(data, portNum=256)

    def stop(self) -> None:
        self._unsubscribe()
        self.interface.close()
