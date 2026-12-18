"""Check the effective round keymap and listener after the shield and keymap are merged."""
import os
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[2]
BUILD = Path(os.getenv("PINCHWING_BUILD_DIR", ROOT / "build/pinchwing-dongle/hotkeys"))
DTS = BUILD / "pinchwing_dongle_round/zephyr/zephyr.dts"


def node(text, name):
    return text.split(f"{name} {{", 1)[1].split("};", 1)[0]


@unittest.skipUnless(DTS.is_file(), "build a round receiver with make ready-dongle first")
class RoundKeymapTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dts = DTS.read_text()
        keymap = cls.dts.split('compatible = "zmk,keymap";', 1)[1]
        cls.layers = re.findall(r"\b(\w+_layer) \{", keymap)
        cls.keys = {}
        for layer in cls.layers:
            bindings = node(keymap, layer).split("bindings = <", 1)[1].split(">", 1)[0]
            cls.keys[layer] = [b.strip() for b in bindings.split("&")[1:]]

    def test_held_and_locked_mouse(self):
        self.assertEqual(self.layers[3], "mouse_layer")
        self.assertEqual(self.layers[11], "mouse_lock_layer")
        self.assertEqual(self.keys["default_layer"][30], "lt_qk 0x3 0x7002a")
        for side in ("l", "r"):
            self.assertIn("bindings = < &tog 0xb >", node(self.dts, "combo_tog_mouse_" + side))
        self.assertIn("layers = < 0x3 0xb >", node(self.dts, "mouse_middle"))
        held = self.keys["mouse_layer"]
        locked = self.keys["mouse_lock_layer"]
        # Left/right click, vertical scroll and back/forward, respectively.
        actions = ["mkp 0x1", "mkp 0x2", "msc 0x14", "msc 0xffec", "mkp 0x8", "mkp 0x10"]
        self.assertEqual([held[i] for i in (5, 7, 6, 15, 14, 16)], actions)
        self.assertEqual([locked[i] for i in (23, 4, 13, 14, 30, 31)], actions)
        self.assertEqual([held[4], held[13], held[30], held[31]], ["dpi 0x1", "dpi 0x0", "trans", "trans"])

    def test_optical_overrides(self):
        listener = self.dts.split("mouse_listener {", 1)[1].split("\n\t};", 1)[0]
        self.assertIn("&zip_xy_scaler 0x0 0x1", listener.split("locked_mouse {", 1)[0])
        self.assertLess(listener.index("locked_mouse {"), listener.index("held_mouse {"))
        locked = node(listener, "locked_mouse")
        self.assertIn("layers = < 0xb >", locked)
        self.assertIn("&zip_xy_transform 0x3", locked)  # Swap XY, then negate X.
        held = node(listener, "held_mouse")
        self.assertIn("layers = < 0x3 >", held)
        self.assertIn("&zip_xy_scaler 0x1 0x1", held)

    def test_guarded_bootloader_on_system(self):
        self.assertEqual(self.layers[5], "sys_layer")
        self.assertEqual(self.keys["default_layer"][19], "lt_qk 0x5 0x7001b")
        system = self.keys["sys_layer"]
        self.assertEqual([i for i, key in enumerate(system) if key == "pw_boot 0x0 0x0"], [0, 7])
        self.assertEqual(system[10], "serious")
        combo = node(self.dts, "boot_round")
        self.assertIn("layers = < 0x5 >", combo)
        self.assertIn("key-positions = < 0x5 0x6 >", combo)
        self.assertIn("bindings = < &pw_boot 0x0 0x0 >", combo)
        guard = node(self.dts, "guarded_bootloader")
        self.assertIn('flavor = "tap-preferred"', guard)
        self.assertIn("tapping-term-ms = < 0x4b0 >", guard)
        self.assertIn("bindings = < &bootloader >, < &none >", guard)
