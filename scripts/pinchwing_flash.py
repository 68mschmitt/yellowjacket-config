#!/usr/bin/env python3
"""Stage and deliver one checked west build per registered Pinchwing board."""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import time

from pinchwing_uf2 import payload


CONFIG = Path.home() / ".config/pinchwing-flash/boards.json"
STATE = Path.home() / ".local/state/pinchwing-flash"
SYS = Path("/sys")
SHIELDS = {
    "round": {"DONGLE_RECEIVER", "ROUND"},
    "left": {"DONGLE_LEFT"},
    "right": {"DONGLE_RIGHT"},
}


def boards():
    ids = json.loads(CONFIG.read_text())
    if (not isinstance(ids, dict) or ids.keys() != SHIELDS.keys()
            or any(not isinstance(s, str) or not re.fullmatch("[A-F0-9]{16}", s)
                   for s in ids.values()) or len(set(ids.values())) != len(ids)):
        raise ValueError(f"{CONFIG}: expected distinct uppercase USB serials for round, left, right")
    return ids


@contextmanager
def locked():
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (STATE / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def marker(role):
    return STATE / f"{role}.ready"


def ticket(role, serial, data):
    return {"role": role, "serial": serial, "sha256": hashlib.sha256(data).hexdigest()}


def stage(role, serial, build):
    # Reject an old pending image even when the replacement fails validation.
    marker(role).unlink(missing_ok=True)
    zephyr = build / "zephyr"
    config = (zephyr / ".config").read_text().splitlines()
    shields = {line.removeprefix("CONFIG_SHIELD_PINCHWING_").removesuffix("=y")
               for line in config if line.startswith("CONFIG_SHIELD_PINCHWING_") and line.endswith("=y")}
    if (shields != SHIELDS[role] or 'CONFIG_BOARD_TARGET="nice_nano@2.0.0/nrf52840/zmk"' not in config
            or "CONFIG_ZMK_SPLIT=y" not in config
            or "CONFIG_ZMK_SETTINGS_RESET_ON_START=y" in config
            or ("CONFIG_ZMK_SPLIT_ROLE_CENTRAL=y" in config) != (role == "round")):
        raise ValueError(f"{build}: not a Pinchwing {role} application build")

    data = (zephyr / "zmk.uf2").read_bytes()
    binary = (zephyr / "zmk.bin").read_bytes()
    if payload(data) != binary + bytes(-len(binary) % 256):
        raise ValueError("UF2 does not match this build's zmk.bin")
    # Snapshot the checked bytes. A subsequent west build may clean its directory.
    (STATE / f"{role}.uf2").write_bytes(data)
    info = ticket(role, serial, data)
    pending = STATE / f"{role}.tmp"
    pending.write_text(json.dumps(info) + "\n")
    pending.replace(marker(role))
    print(f"{role}: ready once, SHA-256 {info['sha256']}")


def ready(role, serial):
    if not marker(role).exists():
        return None
    data = (STATE / f"{role}.uf2").read_bytes()
    if json.loads(marker(role).read_text()) != ticket(role, serial, data):
        raise ValueError(f"{role}: serial, role or image checksum changed; stage again")
    payload(data)
    return data


def events(lines):
    """udevadm monitor separates property lists with a blank line."""
    event = {}
    for line in lines:
        if not line.strip():
            if (event.get("ACTION") == "add" and event.get("DEVTYPE") == "disk"
                    and event.get("ID_FS_TYPE") == "vfat" and event.get("ID_FS_LABEL") == "NICENANO"):
                yield event
            event = {}
        elif "=" in line:
            key, value = line.rstrip("\n").split("=", 1)
            event[key] = value


def attr(path, name):
    return (path / name).read_text().strip()


def device_number(name):
    info = os.stat(name)
    if not stat.S_ISBLK(info.st_mode):
        raise ValueError("not a block device")
    return info.st_rdev


def bootloader(event):
    """Check the live disk instance and its USB parent, independent of mount name or port."""
    device = Path(event["DEVNAME"])
    if not re.fullmatch(r"/dev/sd[a-z]+", str(device)):
        raise ValueError("unexpected block device")
    disk = (SYS / "class/block" / device.name).resolve(strict=True)
    number = device_number(device)
    if (str(disk) != str(SYS) + event["DEVPATH"] or attr(disk, "diskseq") != event["DISKSEQ"]
            or attr(disk, "dev") != f"{os.major(number)}:{os.minor(number)}"):
        raise ValueError("stale disk event")
    for usb in disk.parents:
        if (usb / "idVendor").exists():
            if (attr(usb, "idVendor") == "239a" and attr(usb, "idProduct") == "00b3"
                    and attr(usb, "product") in {"nice!nano", "nice!nano v2"}):
                return usb, attr(usb, "serial")
            break
    raise ValueError("unrecognized bootloader")


def mount(device):
    # A desktop automounter may have won the race, or UDisks may still be
    # processing the add event. Always query the mount by its source device.
    for attempt in range(6):
        found = subprocess.run(["findmnt", "-J", "-S", device, "-o", "TARGET,FSTYPE,OPTIONS"],
                               capture_output=True, text=True, timeout=5)
        if found.returncode == 0:
            entries = json.loads(found.stdout)["filesystems"]
            if (len(entries) != 1 or entries[0]["fstype"] != "vfat"
                    or "rw" not in entries[0]["options"].split(",")):
                raise ValueError("expected one writable FAT mount")
            return Path(entries[0]["target"])
        if attempt == 5:
            raise OSError(f"could not mount {device}: {result.stderr.strip()}")
        result = subprocess.run(["udisksctl", "mount", "--no-user-interaction", "-b", device],
                                capture_output=True, text=True, timeout=10)
        time.sleep(0.25)


def transfer(event, usb, serial, role, data):
    directory = os.open(mount(event["DEVNAME"]), os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
    try:
        if os.fstat(directory).st_dev != device_number(event["DEVNAME"]):
            raise ValueError("mount no longer belongs to the selected device")
        with os.fdopen(os.open("INFO_UF2.TXT", os.O_RDONLY | os.O_NOFOLLOW, dir_fd=directory), "rb") as f:
            info = f.read(4096)
        if b"UF2 Bootloader" not in info or b"Board-ID: nRF52840-" not in info:
            raise ValueError("missing nRF52840 UF2 bootloader identification")
        if bootloader(event) != (usb, serial):
            raise ValueError("device changed during mount")

        # A reboot may disconnect the volume before fsync returns. Consume the
        # request before the first write, even if the outcome is uncertain.
        marker(role).unlink()
        print(f"{role}: sending {len(data)} bytes, SHA-256 {hashlib.sha256(data).hexdigest()}")
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW
        with os.fdopen(os.open("PINCH.UF2", flags, 0o600, dir_fd=directory), "wb") as f:
            f.write(data)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError as error:
                print(f"{role}: sync error during possible reboot: {error}; verify on hardware")
    finally:
        os.close(directory)


def returned(usb, serial):
    for _ in range(60):
        try:
            if (attr(usb, "idVendor") == "1d50" and attr(usb, "idProduct") == "615e"
                    and attr(usb, "serial") == serial and attr(usb, "product") == "Pinchwing USB"):
                return True
        except OSError:
            pass  # The USB device vanishes briefly during reboot.
        time.sleep(0.25)
    return False


def handle(event):
    usb, serial = bootloader(event)
    with locked():
        role = next((r for r, s in boards().items() if s == serial), None)
        if role is None:
            print("Ignoring unregistered nice!nano")
            return
        data = ready(role, serial)
        if data is None:
            print(f"{role}: no update staged; leaving bootloader alone")
            return
        transfer(event, usb, serial, role, data)
    if returned(usb, serial):
        print(f"{role}: same board returned as Pinchwing USB")
    else:
        print(f"{role}: reboot unconfirmed; check the board before staging again")


def watch():
    boards()
    cmd = ["stdbuf", "-oL", "udevadm", "monitor", "--udev", "--property", "--subsystem-match=block"]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True, errors="replace") as monitor:
        print("Waiting for new Pinchwing bootloader drives")
        for event in events(monitor.stdout):
            try:
                handle(event)
            except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
                print(f"Update stopped: {error}")
    raise SystemExit("udevadm monitor stopped")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    stage_cmd = commands.add_parser("stage", help="arm a single update from a west build directory")
    stage_cmd.add_argument("role", choices=SHIELDS)
    stage_cmd.add_argument("build", type=Path)
    cancel = commands.add_parser("disarm", help="cancel pending updates")
    cancel.add_argument("roles", nargs="+", choices=[*SHIELDS, "all"])
    commands.add_parser("status", help="verify and show pending updates")
    commands.add_parser("watch", help="watch for new bootloader drives")
    args = parser.parse_args()
    if args.command == "watch":
        return watch()
    with locked():
        if args.command == "disarm":
            for role in SHIELDS if "all" in args.roles else args.roles:
                marker(role).unlink(missing_ok=True)
                print(f"{role}: disarmed")
        elif args.command == "stage":
            stage(args.role, boards()[args.role], args.build)
        else:
            for role, serial in boards().items():
                data = ready(role, serial)
                state = f"ready once, SHA-256 {hashlib.sha256(data).hexdigest()}" if data else "idle"
                print(f"{role} (…{serial[-4:]}): {state}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        raise SystemExit(str(error))
