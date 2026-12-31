"""Local performance and gaming readiness remains read-only and bounded."""
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import Mock
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "overlay/usr/lib/@OS_ID@"))
import gaming_readiness as G


class GamingReadinessTests(unittest.TestCase):
    def test_thermal_snapshot_valid_invalid_and_missing(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            for i, (name, temp) in enumerate((("cpu_pkg", "45000"), ("bad sensor", "40000"),
                                              ("gpu", "invalid"), ("over", "999999"), ("ambient", "-1000"))):
                z = root / f"thermal_zone{i}"; z.mkdir()
                (z / "type").write_text(name); (z / "temp").write_text(temp)
            self.assertEqual(G.thermal_snapshot(root), (("cpu_pkg", 45.0), ("ambient", -1.0)))
            self.assertEqual(G.thermal_snapshot(root / "missing"), ())

    def test_readiness_distinguishes_missing_from_known_and_does_not_launch(self):
        which = Mock(side_effect=lambda name: "/usr/bin/gamemoderun" if name == "gamemoderun" else None)
        text = G.readiness_report(memory=lambda: {"total": 0}, power=lambda: {},
                                  gpu=lambda: {"available": False}, thermal=lambda: (), which=which)
        self.assertIn("Memory available: Unavailable", text)
        self.assertIn("Graphics: Inventory unavailable", text)
        self.assertIn("not mean the system is cool", text)
        self.assertIn("GameMode launcher: Found on PATH", text)
        self.assertEqual([c.args[0] for c in which.call_args_list], ["gamemoderun", "steam"])
        text = G.readiness_report(memory=lambda: {"total": 8 * 1024**3, "available": 3 * 1024**3},
                                  power=lambda: {"power_profile": "balanced", "ac_online": False},
                                  gpu=lambda: {"available": True, "devices": [{"description": "GPU", "driver": None}]},
                                  thermal=lambda: (("cpu", 50.0),), which=which)
        self.assertIn("3.0 GiB of 8.0 GiB", text)
        self.assertIn("GPU — driver: Not reported", text)
        self.assertIn("cpu: 50.0 °C", text)
        self.assertIn("External power: Offline", text)

    def test_actions_are_reviewed_native_routes(self):
        self.assertEqual(len(G.ACTIONS), 8)
        for title, detail, action in G.ACTIONS:
            self.assertTrue(title and detail)
            if isinstance(action, str):
                self.assertIn(action, ("speed", "compatibility-guide"))
            else:
                self.assertIn(action[0], (G.OS_ID + "-jobs", "systemsettings", "plasma-discover"))
        self.assertIn(("plasma-discover", "--search", "Steam"), [row[2] for row in G.ACTIONS])


if __name__ == "__main__":
    unittest.main()
