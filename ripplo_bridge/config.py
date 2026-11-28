from transport import Transport

AUTO_ORDER: tuple[str, ...] = ("serial", "tcp", "ble")
TRANSPORT: str = "auto"
SERIAL_DEV_PATH: str = ""
TCP_HOST: str = ""
BLE_ADDRESS: str = ""
RIPPLO_PORT: int = 256
LISTEN_HOST: str = "0.0.0.0"
LISTEN_PORT: int = 5600


def create_transport(name: str) -> Transport:
    if name == "serial":
        from serial_transport import SerialTransport
        return SerialTransport(SERIAL_DEV_PATH or None)
    if name == "tcp":
        from tcp_transport import TcpTransport
        return TcpTransport(TCP_HOST)
    if name == "ble":
        from ble_transport import BleTransport
        return BleTransport(BLE_ADDRESS)
    if name == "listen":
        from listen_transport import ListenTransport
        return ListenTransport(LISTEN_HOST, LISTEN_PORT)
    raise ValueError(f"Unknown transport: {name!r}")


def candidates() -> list[str]:
    if TRANSPORT != "auto":
        return [TRANSPORT]
    return [n for n in AUTO_ORDER if n != "tcp" or TCP_HOST]
