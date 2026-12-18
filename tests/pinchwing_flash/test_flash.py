"""Use a temporary sysfs tree, mount and state directory. Never touch a real board."""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import pinchwing_flash as flash


IDS = {"round": "A" * 16, "left": "B" * 16, "right": "C" * 16}


def image(role):
    block = bytearray(512)
    struct.pack_into("<8I", block, 0, 0x0A324655, 0x9E5D5157, 0x2000, 0x26000,
                     256, 0, 1, 0xADA52840)
    block[32:32 + len(role)] = role.encode()
    struct.pack_into("<I", block, 508, 0x0AB16F30)
    return bytes(block)


class FlashTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.build = root / "build"
        self.zephyr = self.build / "zephyr"
        self.zephyr.mkdir(parents=True)
        self.drive = root / "NICENANO1"
        self.drive.mkdir()
        self.target = self.drive / "PINCH.UF2"
        self.info = self.drive / "INFO_UF2.TXT"
        self.info.write_text("UF2 Bootloader 0.6.0\r\nBoard-ID: nRF52840-nicenano\r\n")

        self.enterContext(patch.multiple(flash, CONFIG=root / "ids.json", STATE=root / "state",
                                         SYS=root / "sys"))
        self.enterContext(patch("builtins.print"))
        flash.CONFIG.write_text(json.dumps(IDS))
        flash.STATE.mkdir()
        self.usb = flash.SYS / "devices/usb1/1-2"
        self.disk = self.usb / "1-2:1.2/host0/block/sdb"
        self.disk.mkdir(parents=True)
        (flash.SYS / "class/block").mkdir(parents=True)
        (flash.SYS / "class/block/sdb").symlink_to(self.disk)
        dev = self.drive.stat().st_dev
        (self.disk / "dev").write_text(f"{os.major(dev)}:{os.minor(dev)}")
        (self.disk / "diskseq").write_text("93")
        self.set_usb(IDS["round"])
        self.event = dict(ACTION="add", DEVNAME="/dev/sdb", DEVTYPE="disk", DISKSEQ="93",
                          DEVPATH="/" + str(self.disk.relative_to(flash.SYS)),
                          ID_FS_TYPE="vfat", ID_FS_LABEL="NICENANO")
        self.number = self.enterContext(patch.object(flash, "device_number", return_value=dev))
        self.mount = self.enterContext(patch.object(flash, "mount", return_value=self.drive))
        self.reboot = self.enterContext(patch.object(flash, "returned", return_value=True))

    def set_usb(self, serial, vendor="239a", product="nice!nano v2"):
        for name, value in dict(serial=serial, idVendor=vendor, idProduct="00b3", product=product).items():
            (self.usb / name).write_text(value)

    def prepare(self, role):
        lines = ['CONFIG_BOARD_TARGET="nice_nano@2.0.0/nrf52840/zmk"', "CONFIG_ZMK_SPLIT=y"]
        if role == "round":
            lines.append("CONFIG_ZMK_SPLIT_ROLE_CENTRAL=y")
        lines += [f"CONFIG_SHIELD_PINCHWING_{s}=y" for s in flash.SHIELDS[role]]
        (self.zephyr / ".config").write_text("\n".join(lines) + "\n")
        (self.zephyr / "zmk.bin").write_bytes(role.encode())
        (self.zephyr / "zmk.uf2").write_bytes(image(role))
        flash.stage(role, IDS[role], self.build)

    def test_each_serial_gets_only_its_own_snapshot_once(self):
        for role in IDS:
            self.prepare(role)
        for role in ("right", "round", "left"):
            self.set_usb(IDS[role], product="nice!nano v2" if role == "round" else "nice!nano")
            flash.handle(self.event)
            self.assertEqual(self.target.read_bytes(), image(role))
            self.target.unlink()
            flash.handle(self.event)
            self.assertFalse(self.target.exists())
        self.assertEqual(self.mount.call_count, 3)
        self.assertEqual(self.reboot.call_count, 3)

    def test_monitor_only_new_bootloader_disks(self):
        def record(**overrides):
            props = self.event | overrides
            return ["UDEV [1.0] add /devices/... (block)\n",
                    *(f"{k}={v}\n" for k, v in props.items()), "\n"]
        stream = (record(ACTION="change") + record(ID_FS_LABEL="BACKUP") + record()
                  + record(ACTION="remove") + record(DEVTYPE="partition") + record(ID_FS_TYPE="ext4"))
        self.assertEqual(list(flash.events(stream)), [self.event])

    def test_wrong_target_reset_and_mismatched_binary(self):
        self.prepare("left")
        with self.assertRaises(ValueError):
            flash.stage("right", IDS["right"], self.build)
        (self.zephyr / "zmk.uf2").write_bytes(image("right"))
        with self.assertRaisesRegex(ValueError, "zmk.bin"):
            flash.stage("left", IDS["left"], self.build)
        self.assertFalse(flash.marker("left").exists())
        self.prepare("round")
        with (self.zephyr / ".config").open("a") as f:
            f.write("CONFIG_ZMK_SETTINGS_RESET_ON_START=y\n")
        with self.assertRaises(ValueError):
            flash.stage("round", IDS["round"], self.build)
        self.assertFalse(flash.marker("round").exists())

    def test_reject_bad_uf2_and_changed_staged_bytes(self):
        for offset in (0, 8, 12, 16, 20, 24, 28, 508):
            bad = bytearray(image("left"))
            bad[offset] ^= 1
            with self.assertRaises(ValueError):
                flash.payload(bad)
        for data in (b"", image("left")[:-1], image("left") * 2048):
            with self.assertRaises(ValueError):
                flash.payload(data)
        self.prepare("round")
        (flash.STATE / "round.uf2").write_bytes(image("right"))
        with self.assertRaisesRegex(ValueError, "checksum"):
            flash.handle(self.event)
        self.mount.assert_not_called()

    def test_reject_wrong_serial_duplicate_registration_and_stale_disk(self):
        self.prepare("round")
        self.set_usb("D" * 16)
        flash.handle(self.event)
        self.set_usb(IDS["round"], vendor="1111")
        with self.assertRaisesRegex(ValueError, "bootloader"):
            flash.handle(self.event)
        self.set_usb(IDS["round"])
        with self.assertRaisesRegex(ValueError, "stale"):
            flash.handle(self.event | {"DISKSEQ": "92"})
        flash.CONFIG.write_text(json.dumps(IDS | {"left": IDS["round"]}))
        with self.assertRaisesRegex(ValueError, "distinct"):
            flash.handle(self.event)
        self.mount.assert_not_called()

    def test_require_real_mount_and_bootloader_file_and_recheck_usb(self):
        self.prepare("round")
        self.number.side_effect = [self.drive.stat().st_dev, 0]
        with self.assertRaisesRegex(ValueError, "mount"):
            flash.handle(self.event)
        self.number.side_effect = None
        self.info.write_text("some other filesystem")
        with self.assertRaisesRegex(ValueError, "identification"):
            flash.handle(self.event)
        self.info.write_text("UF2 Bootloader\nBoard-ID: nRF52840-nicenano\n")
        def swapped(device):
            self.set_usb(IDS["left"])
            return self.drive
        self.mount.side_effect = swapped
        with self.assertRaisesRegex(ValueError, "changed"):
            flash.handle(self.event)
        self.assertFalse(self.target.exists())

    def test_never_overwrite_existing_file_or_retry_uncertain_transfer(self):
        self.prepare("round")
        self.target.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            flash.handle(self.event)
        self.assertEqual(self.target.read_bytes(), b"existing")
        self.target.unlink()
        self.prepare("round")
        with patch.object(os, "fsync", side_effect=OSError("reboot")):
            flash.handle(self.event)
        self.assertEqual(self.target.read_bytes(), image("round"))
        self.assertFalse(flash.marker("round").exists())
        self.reboot.assert_called_once_with(self.usb, IDS["round"])


class MountTest(unittest.TestCase):
    def test_mount_race_uses_actual_source(self):
        ok = {"filesystems": [{"target": "/run/media/me/NICENANO1", "fstype": "vfat", "options": "rw"}]}
        with patch.object(subprocess, "run") as run, patch.object(flash.time, "sleep"):
            run.side_effect = [subprocess.CompletedProcess([], 1), subprocess.CompletedProcess([], 1),
                               subprocess.CompletedProcess([], 0, json.dumps(ok))]
            self.assertEqual(flash.mount("/dev/sdb"), Path("/run/media/me/NICENANO1"))
            for call in run.call_args_list:
                self.assertIn("/dev/sdb", call.args[0])
            self.assertIn("--no-user-interaction", run.call_args_list[1].args[0])
