#!/usr/bin/env python3
"""Exercise Zephyr's central spacing calculation from a local nRF52840 receiver build."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile


def preprocess(commands, suffix):
    # Use the build's own Kconfig, radio timings, packet sizes and ticker clock.
    entry = next(row for row in commands if row["file"].endswith(suffix))
    args = shlex.split(entry["command"])
    return subprocess.check_output(
        args[:args.index("-o")] + ["-E", "-P", entry["file"]],
        cwd=entry["directory"], text=True)


def function(source, signature):
    start = source.rindex(signature + "(")
    return source[start:source.index("\n}", start) + 2] + "\n"


# One existing 1M central link. Stub the ticker lookup, leaving the controller
# to calculate the reservation, minimum spacing, rounding and jitter margin.
fixture = r"""
#include <stdint.h>
#include <stdio.h>
#define TICKER_ID_CONN_BASE 1
#define TICKER_ID_CONN_LAST 1
struct ull_hdr { uint32_t ticks_slot; };
struct ll_conn { struct ull_hdr ull; struct { uint8_t role, phy_tx, phy_flags; } lll; };
static struct ll_conn *ll_conn_get(uint16_t handle) {
    static struct ll_conn first = {.lll.phy_tx = 1};
    return &first;
}
#define lll_radio_tx_ready_delay_get hal_radio_tx_ready_delay_us_get
static uint8_t after_match_slot_get(uint8_t user, uint32_t duration,
        _Bool (*match)(uint8_t, uint32_t, uint32_t, void *),
        struct ull_hdr *(*get)(uint8_t, uint32_t *), uint32_t *anchor,
        uint32_t *expires, uint32_t *remainder, uint32_t *slot) {
    *anchor = *expires = 0;
    *remainder = 1000000; /* First event at 1 us, in picoseconds. */
    if (!match(TICKER_ID_CONN_BASE, 0, 0, NULL) || !get(TICKER_ID_CONN_BASE, slot))
        return UINT8_MAX;
    return TICKER_ID_CONN_BASE;
}
"""


def check(build):
    config = dict(line.split("=", 1) for line in (build / "zephyr/.config").read_text().splitlines()
                  if line.startswith("CONFIG_"))
    if config.get("CONFIG_ZMK_SPLIT_BLE_CENTRAL_PERIPHERALS") != "2":
        raise SystemExit(f"{build}: expected a two-half receiver")
    if config.get("CONFIG_BT_CTLR_SCHED_ADVANCED") != "y":
        raise SystemExit(f"{build}: central spacing requires advanced scheduling")
    # In low-latency mode the ticker lookup itself adds preparation time.
    if config.get("CONFIG_BT_CTLR_LOW_LAT") == "y":
        raise SystemExit(f"{build}: fixture does not model low-latency ticker overhead")
    interval = int(config["CONFIG_ZMK_SPLIT_BLE_PREF_INT"]) * 1250
    commands = json.loads((build / "compile_commands.json").read_text())
    sched = preprocess(commands, "ll_sw/ull_sched.c")
    radio = preprocess(commands, "nordic/hal/nrf5/radio/radio.c")
    source = fixture + function(radio, "static inline uint32_t hal_radio_tx_ready_delay_us_get")
    for signature in ("static inline void hal_ticker_remove_jitter",
                      "static struct ull_hdr *ull_hdr_get_cb",
                      "static _Bool ticker_match_cen_op_cb",
                      "int ull_sched_after_cen_slot_get"):
        source += function(sched, signature)
    source += r"""
int main(void) {
    uint32_t anchor, offset;
    if (ull_sched_after_cen_slot_get(0, 0, &anchor, &offset)) return 1;
    printf("%u\n", offset - 1);
    return 0;
}
"""
    with tempfile.TemporaryDirectory() as temp:
        exe = Path(temp) / "spacing"
        subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Werror",
                        "-x", "c", "-", "-o", exe], input=source, text=True, check=True)
        first = int(subprocess.check_output([exe]))
    second = interval - first
    print(f"{build.name}: gap to next link, right first {first} us, right second {second} us")
    if first != second or interval != 7500:
        raise SystemExit("Expected equal spacing within a 7.5 ms split interval")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(f"Usage: {sys.argv[0]} receiver-build-dir [...]")
    for directory in sys.argv[1:]:
        check(Path(directory))
