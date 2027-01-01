"""Unit tests for the serial connection."""

from stm32loader.uart import SerialConnection


def test_connect_accepts_a_pyserial_url():
    connection = SerialConnection("loop://", baud_rate=57600, parity="E")
    connection.connect()

    port = connection.serial_connection
    assert (port.baudrate, port.bytesize, port.parity, port.stopbits) == (57600, 8, "E", 1)
    connection.enable_reset(True)
    connection.enable_boot0(True)
    connection.write(b"\x7f")
    assert connection.read() == b"\x7f"

    connection.disconnect()
