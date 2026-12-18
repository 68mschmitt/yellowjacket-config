# Pinchwing USB updates on Linux

The round receiver handles all three [ZMK bootloader](https://zmk.dev/docs/keymaps/behaviors/reset)
shortcuts. The local `pinchwing-flash.service` watches for new USB drives and
sends each registered board its own staged image once.

## First update

With the service running and **round** listed as ready by `pinchwing-flash status`,
double-tap the **dongle's reset button**. Leave it plugged in until it restarts.
This installs the shortcuts on a receiver that predates them. The existing
Pinchwing halves already include `&bootloader`; keep their pairing and firmware.
No settings reset is needed.

## Updating a board

1. Build and stage the board you intend to update. On the configured workstation,
   run `pinchwing-build round`, `pinchwing-build left`, or `pinchwing-build right`.
   With no arguments it builds and stages all three. `pinchwing-flash status`
   checks the pending images and shows their SHA-256 hashes.
2. Connect the **target board** to this computer with a USB data cable. For
   a half, keep it linked to the powered dongle as well. The bootloader
   command travels over the split link; the UF2 travels over the target's USB cable.
3. From Base, **hold X** until **System** appears. Keep holding X and hold
   the following key or chord for **1.2 seconds**. Release when the board restarts.

   | Board | While holding X |
   | --- | --- |
   | Left half | Hold W |
   | Right half | Hold Y |
   | Round dongle | Press L + U together (within 65 ms) and hold both |

   On System, a short tap of W, Y or the L + U chord does nothing. ZMK routes
   the individual keys to their physical halves and the combo to the receiver.

4. Wait for that board to reconnect before updating another. Watch progress with
   `journalctl --user -fu pinchwing-flash.service`. A matching USB reconnection
   indicates a reboot. Check the new behavior on hardware to confirm the version.

**Manual double-reset also triggers an armed update.** Run
`pinchwing-flash disarm round` (or `disarm all`) before manual recovery.
An unarmed shortcut still enters the bootloader. With no pending image, the
service leaves it alone; tap reset once to return to the installed firmware.
To stop automatic updates entirely, run
`systemctl --user disable --now pinchwing-flash.service`.

## Building and staging

The workstation's `~/.local/bin/pinchwing-build` uses its pinned west workspace
and Python environment under `~/.local/share/pinchwing-build/`. With a normal
[build environment](../hardware/pinchwing-dongle.md#build), the equivalent
commands from this branch are:

```sh
make ready-dongle TARGETS=round
make ready-dongle TARGETS="left right"
make test-flash
```

`make ready-dongle` defaults to all three. It clears pending updates for the
requested targets before rebuilding. The output is under
`build/firmware/pinchwing-dongle/development/hotkeys/`. Regular `make build-dongle`
and standalone west builds leave the queue alone. To stage a completed west
build without rebuilding, pass its directory containing `zephyr/`, for example:

```sh
pinchwing-flash stage round build/pinchwing-dongle/hotkeys/pinchwing_dongle_round
```

Staging checks the build's board, shield and split role, rejects settings reset,
validates the UF2 block addresses, family and size, and compares its payload
to `zmk.bin`. The service uses private snapshots in `~/.local/state/pinchwing-flash/`.
Each pending update stays armed across logins until used, replaced or disarmed.
A write consumes the update even if the board disconnects during sync. Inspect
the board and journal before staging it again.

## Local setup and maintenance

The watcher runs as the logged-in user and needs Python 3, `udevadm`,
`stdbuf`, `findmnt`, and UDisks with permission to mount removable media.
Board serials stay in `~/.config/pinchwing-flash/boards.json`. This file maps
`round`, `left` and `right` to distinct 16-digit uppercase hexadecimal USB
serials. When replacing a board, disarm first and verify the new serial with
that board connected individually. The three drives share the `NICENANO` label.

To install or refresh the watcher after configuring the serials:

```sh
dest="$HOME/.local/share/pinchwing-flash"
mkdir -p "$dest" "$HOME/.local/bin" "$HOME/.config/systemd/user"
install -m 700 scripts/pinchwing_flash.py "$dest/"
install -m 600 scripts/pinchwing_uf2.py "$dest/"
ln -sfn "$dest/pinchwing_flash.py" "$HOME/.local/bin/pinchwing-flash"
install -m 644 scripts/pinchwing-flash.service "$HOME/.config/systemd/user/"
systemctl --user daemon-reload
systemctl --user enable pinchwing-flash.service
systemctl --user restart pinchwing-flash.service
```

The watcher checks a new disk's USB parent, bootloader ID (`239a:00b3`),
serial, disk sequence, writable FAT mount and `INFO_UF2.TXT`. It rechecks
the device and staged checksum before transfer. It ignores existing mounts at
startup and unregistered devices. The installed copy stays available when
switching Git branches. `make test-flash` uses temporary devices and files;
its compiled keymap checks run when the round build tree exists.
