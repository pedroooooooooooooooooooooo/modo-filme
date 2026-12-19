import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from modo_filme.detector import System, Player, Result, discover_players, gpu_vendor
from modo_filme.profiles import generate
from modo_filme.installer import apply, restore, InstallError, validate

class Profiles(unittest.TestCase):
    def test_intel(self):
        p = generate(System(vaapi=True), "Intel")
        self.assertEqual(p.options["hwdec"][0], "vaapi")
        self.assertEqual(p.options["vo"][0], "gpu")
        self.assertEqual(p.options["audio-spdif"][0], "")
        self.assertNotIn("chroma-scaler", p.config())
        self.assertNotIn("glsl-shaders", p.config())
    def test_amd(self):
        p = generate(System(vaapi=True, vulkan=True), "AMD", "hdmi")
        self.assertEqual(p.options["vo"][0], "gpu-next")
        self.assertEqual(p.options["tone-mapping"][0], "spline")
        self.assertIn("truehd", p.options["audio-spdif"][0])
    def test_nvidia(self):
        p = generate(System(vulkan=True), "NVIDIA")
        self.assertEqual(p.options["hwdec"][0], "nvdec")
        self.assertEqual(generate(System(vulkan=True), "NVIDIA", conservative=True).options["hwdec"][0], "auto-safe")
    def test_gpu_vendor(self):
        self.assertEqual(gpu_vendor("Intel UHD [8086:1234]"), "Intel")
        self.assertEqual(gpu_vendor("AMD Radeon [1002:abcd]"), "AMD")
        self.assertEqual(gpu_vendor("NVIDIA [10de:4321]"), "NVIDIA")
    def test_mpc_qt(self):
        self.assertNotIn("vo=", generate(System(), "Intel").tweaks())
        with TemporaryDirectory() as folder:
            p = discover_players("io.mpv.Mpv\nio.github.mpc_qt.mpc-qt", "mpv 0.39", Path(folder))
            self.assertTrue(any(x.manual for x in p))
            self.assertTrue(any(x.kind == "snap" for x in p))
            self.assertTrue(any(x.kind == "flatpak" for x in p))

class Installer(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "mpv.conf"
        self.player = Player("test", "native", self.path, ("fake-mpv",))
        self.profile = generate(System(), "Genérica")
    @patch("modo_filme.installer.run", return_value=Result(0, ""))
    def test_apply_restore(self, mocked):
        self.path.write_text("old")
        apply(self.player, self.profile)
        self.assertEqual(self.path.with_name("mpv.conf.bak").read_text(), "old")
        self.assertIn("target-trc=gamma2.2", self.path.read_text())
        restore(self.player)
        self.assertEqual(self.path.read_text(), "old")
        self.assertIn("--idle=once", mocked.call_args.args)
    @patch("modo_filme.installer.run", return_value=Result(0, ""))
    def test_absent_restore(self, _):
        apply(self.player, self.profile)
        restore(self.player)
        self.assertFalse(self.path.exists())
    @patch("modo_filme.installer.run", return_value=Result(1, "invalid value"))
    def test_validation_failure_preserves(self, _):
        self.path.write_text("old")
        with self.assertRaises(InstallError): apply(self.player, self.profile)
        self.assertEqual(self.path.read_text(), "old")
        self.assertFalse(self.path.with_name("mpv.conf.bak").exists())
    @patch("modo_filme.installer.run", return_value=Result(0, "Warning: deprecated option"))
    def test_deprecation_is_error(self, _):
        with self.assertRaises(InstallError): validate(self.player, self.profile)
    @patch("modo_filme.installer.run", return_value=Result(0, ""))
    def test_symlink_rejected(self, _):
        other = self.path.with_name("other")
        other.write_text("safe")
        self.path.symlink_to(other)
        with self.assertRaises(InstallError): apply(self.player, self.profile)
        self.assertEqual(other.read_text(), "safe")

if __name__ == "__main__":
    unittest.main()
