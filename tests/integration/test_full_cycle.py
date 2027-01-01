from pathlib import Path

import pytest

from stm32loader.bootloader import Stm32Bootloader
from stm32loader.emulated.fake import FakeConfiguration, FakeConnection
from stm32loader.main import Stm32Loader

FIRMWARE_FILE = Path(__file__).parent / "../../firmware/generic_boot20_pc13.binary.bin"


def test_erase_write_verify_passes():
    loader = Stm32Loader()
    loader.configuration = FakeConfiguration(
        erase=True,
        write=True,
        verify=True,
        write_protect=False,
        write_unprotect=False,
        firmware_file=FIRMWARE_FILE,
        family=None,
    )
    loader.connection = FakeConnection()
    loader.stm32 = Stm32Bootloader(loader.connection, device_family="F1")

    loader.detect_device()
    loader.read_device_uid()
    loader.read_flash_size()
    loader.perform_commands()


def test_write_protect_passes():
    loader = Stm32Loader()
    loader.configuration = FakeConfiguration(
        erase=False,
        write=False,
        verify=False,
        write_protect=True,
        write_unprotect=True,
        firmware_file=None,
        family=None,
    )
    loader.connection = FakeConnection()
    loader.stm32 = Stm32Bootloader(loader.connection)

    loader.detect_device()
    loader.read_device_uid()
    loader.read_flash_size()
    loader.perform_commands()


def test_erase_resets_flash_to_0xff():
    loader = Stm32Loader()
    loader.configuration = FakeConfiguration(
        erase=True,
        write=False,
        verify=False,
        write_protect=False,
        write_unprotect=False,
        firmware_file=None,
        family=None,
    )
    loader.connection = FakeConnection()
    loader.connection.flash_memory[:] = b"\x00" * len(loader.connection.flash_memory)
    loader.stm32 = Stm32Bootloader(loader.connection, device_family="F1")

    loader.detect_device()
    loader.perform_commands()

    assert all(byte == 0xFF for byte in loader.connection.flash_memory)


def h533_loader(firmware_file, flash_size_kib):
    loader = Stm32Loader()
    loader.configuration = FakeConfiguration(
        erase=False,
        write=True,
        verify=True,
        write_protect=False,
        write_unprotect=False,
        firmware_file=firmware_file,
    )
    loader.configuration.auto_erase = True
    loader.connection = FakeConnection()
    loader.connection.COMMAND_RESPONSES = {
        **FakeConnection.COMMAND_RESPONSES,
        Stm32Bootloader.Command.GET_ID: [1, [0x04, 0x78]],
    }
    loader.connection.READ_RESPONSES = {
        (0x_08FF_F80C, 2): [list(flash_size_kib.to_bytes(2, "little"))],
    }
    loader.stm32 = Stm32Bootloader(loader.connection)

    loader.detect_device()
    loader.read_device_uid()
    loader.read_flash_size()
    return loader


def test_auto_erase_write_verify_passes_on_h533(tmp_path):
    # Not a multiple of the transfer size or of the 8 KB sector size.
    firmware = bytes(range(256)) * 40 + b"\x01\x02\x03\x04"
    firmware_file = tmp_path / "firmware.bin"
    firmware_file.write_bytes(firmware)

    loader = h533_loader(firmware_file, flash_size_kib=512)
    loader.perform_commands()

    assert loader.stm32.device.device_name == "STM32H523xx/533xx"
    assert loader.stm32.pages_covering_range(0x0800_0000, 0x0800_0000 + len(firmware)) == [0, 1]
    assert loader.connection.flash_memory[: len(firmware)] == firmware


def test_image_larger_than_the_flash_of_a_small_h523_is_refused(tmp_path):
    firmware_file = tmp_path / "firmware.bin"
    firmware_file.write_bytes(b"\x01" * (256 * 1024 + 4))

    loader = h533_loader(firmware_file, flash_size_kib=256)
    with pytest.raises(SystemExit):
        loader.perform_commands()

    assert not any(loader.connection.flash_memory)

    # The same image fits the larger parts.
    h533_loader(firmware_file, flash_size_kib=512).perform_commands()
