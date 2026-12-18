# Layer-aware cat display

## Round receiver controls

These experiments run on the **Pinchwing round receiver**. Keep the existing
half firmware and pairing. The plain and SHARP receivers keep their controls.

- **Hold Backspace:** use the original **Mouse** layer while held.
- **Tap Tab + V or Enter + K together:** toggle the separate **Mouse 90 CW**
  layer. Rightward motion moves the pointer down; downward motion moves it
  left. Use either combo again to unlock. While locked, Backspace is MB4.
- **Hold X for System, then tap S:** toggle **Serious Mode**. The cat puts on
  a tie and gets to work. Repeat to clock out. This is a local display action;
  the host receives no S keystroke. A reboot starts in normal mode.
- **Update firmware:** see the [per-board bootloader shortcuts](auto-flash.md).

| Action | Mouse (held) | Mouse 90 CW (locked) |
| --- | --- | --- |
| Left / right click | L / Y | K / J |
| Scroll up / down | U / E | M / N |
| Scroll left / right | H / period | H / L |
| MB4 / MB5 | N / I | Backspace / Enter |
| Middle click | Comma or U + E | U + E |
| DPI up / down | J / M or B / G | B / G |

Both layers keep W/F/P for right/middle/left click and share the mouse
chase. `config/pinchwing_dongle.keymap` selects the optical transform by
layer. The receiver suppresses optical motion outside both layers.

## Playing along

Key presses still perform their usual actions. Use the
[desktop preview](../../previews/cat-layers/README.md) to play without sending
input to another application. Normal and Serious Mode share the same triggers:

| Layer | Trigger | Normal / Serious Mode |
| --- | --- | --- |
| Base | Alternate hands for six beats | Drum solo / clear the inbox |
| Number | Three taps | Tuna jackpot / approve the budget |
| Arrows | Three taps | Rocket launch / flying briefcase |
| Mouse | Tap the left or right half as the mouse reaches that paw | Bounce and stars / case closed |
| Functions | Two taps | Double spell / stamp a nap permit |
| System | Two taps | Signal boost / reply all |
| Brackets | Match `{}`, `()` or `[]` using F/P, S/T or C/D | Hearts / file folders |
| No Mods | Five taps | Print a page / send a memo |
| RecSel, PlaySel | Enter the register picker | Clapperboard or music / office briefing |
| Recording | Four taps | Platinum tape / approve the minutes |

Keep successive taps less than 900 ms apart. A mouse catch uses the last
displayed position and needs a fresh press on the matching side. Tapping
early or on the other side misses. A catch plays for 1.1 seconds before the
chase resumes. Layer and mode changes clear unfinished streaks.

## Source map

| Path | Responsibility |
| --- | --- |
| `src/display/pinchwing_status.c` | Layer/WPM/DPI/link/power dashboard |
| `src/display/pinchwing_pet.c` | Original cat, paw events, layer selection, idle and warp |
| `src/display/pinchwing_scenes.c` | Press reactions, mouse chase, office props and recording overlay |
| `src/display/assets/bongo_cat/` | Unmodified upstream artwork and MIT attribution |
| `src/display/bongo_cat.c` | Generated indexed body/paw images |
| `src/display/cat_overlays.c` | Generated prop tiles, icons, goals and captions |
| `previews/cat-layers/` | Browser demo, overlay artwork and activity definitions |
| `tests/pinchwing_display/` | Real LVGL render/heap regression harness |

Firmware reuses the original 192×96 cat and independent up/down paws. Layer
props are exported directly from the approved browser drawings into 24×24 I4
tiles. Identical tiles are shared. Each tile decodes to only 2,304 bytes.
Two prop poses alternate at 10 Hz timer boundaries, faster after key activity;
the mouse separately scurries across the scene. This is a compact two-pose
adaptation of the browser's continuous prop motion.

Layer names select scenes, rather than hard-coded active-layer indices.
Recording becomes an overlay on any other active working layer; on Base it
selects the tape-recorder scene. Layer changes wake the cat. After 15 seconds
without keypresses the paws rest down and props stop, while a Z caption floats.
The recording badge keeps blinking while recording. Base retains WPM warp.

Draw order: starfield → body and expression → resting paws → props, accents and
recording badge → moving paws.
All LVGL changes run on the existing display queue. Sprite positions and poses
are reused; the frame loop does not continuously create/delete UI objects.

## Regeneration

```sh
python3 scripts/convert-bongo-cat.py       # Pillow
python3 scripts/convert-cat-overlays.py    # Pillow + Chromium
```

Generated C files are checked in, so ordinary firmware builds need neither
Pillow nor Chromium. The demo's `?export` mode emits transparent overlay frames
and the activity table. Keep each floating accent in the single 24×24 tile
centred at (108, 132) and its `CAT_` identifier in `cat_overlays.h`.
Keep asset attribution beside the original sprites.

## Verification

```sh
LVGL_DIR=/path/to/workspace/modules/lib/gui/lvgl \
  bash tests/pinchwing_display/run.sh
python3 scripts/check-pinchwing-uf2.py /path/to/pinchwing_dongle_round.uf2
```

The display test compiles the actual renderer against the firmware's LVGL
checkout with a 48 KiB heap. It checks both mouse scenes, swats, streaks,
both modes, recording over another layer, sleep/wake, and warp, and writes native-resolution
PPM captures under `build/tests/pinchwing-display/`. After a round build with
`make ready-dongle`, `make test-flash` checks the merged keymap, optical
transforms and bootloader bindings. Verify pointer movement, SPI timing and
on-device appearance on hardware.
