from meshtastic.tcp_interface import TCPInterface

from transport import OnPacket, Transport


class TcpTransport(Transport):
    def __init__(self, host: str) -> None:
        self._host = host

    def start(self, on_packet: OnPacket) -> None:
        self.interface = TCPInterface(hostname=self._host)
        self._subscribe(on_packet)

    def send(self, data: bytes) -> None:
        self.interface.sendData(data, portNum=256)

    def stop(self) -> None:
        self._unsubscribe()
        self.interface.close()
