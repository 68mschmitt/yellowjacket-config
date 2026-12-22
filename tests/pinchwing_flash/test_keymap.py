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
        self.assertEqual([layer for layer in self.layers if "mouse" in layer], ["mouse_layer"])
        self.assertEqual(self.keys["default_layer"][30], "lt_qk 0x3 0x7002a")
        for side, positions in (("l", "0x1d 0x16"), ("r", "0x1f 0x17")):
            combo = node(self.dts, "combo_tog_mouse_" + side)
            self.assertIn(f"key-positions = < {positions} >", combo)
            self.assertIn("bindings = < &tog 0x3 >", combo)
        middle = node(self.dts, "mouse_middle")
        self.assertIn("layers = < 0x3 >", middle)
        self.assertIn("key-positions = < 0x6 0xf >", middle)
        self.assertIn("bindings = < &mkp 0x4 >", middle)

        mouse = self.keys["mouse_layer"]
        # L/Y clicks, U/E scroll, N/I back/forward, J/M DPI, transparent thumbs.
        self.assertEqual([mouse[i] for i in (5, 7, 6, 15, 14, 16)],
                         ["mkp 0x1", "mkp 0x2", "msc 0x14", "msc 0xffec", "mkp 0x8", "mkp 0x10"])
        self.assertEqual([mouse[i] for i in (4, 13, 30, 31)], ["dpi 0x1", "dpi 0x0", "trans", "trans"])

    def test_unrotated_motion_only_on_mouse(self):
        listener = self.dts.split("mouse_listener {", 1)[1].split("\n\t};", 1)[0]
        self.assertNotIn("&zip_xy_transform", listener)
        self.assertIn("input-processors = < &zip_xy_scaler 0x0 0x1 >", listener.split("mouse_layer {", 1)[0])
        mouse = node(listener, "mouse_layer")
        self.assertIn("layers = < 0x3 >", mouse)
        self.assertIn("input-processors = < &zip_xy_scaler 0x1 0x1 >", mouse)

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
