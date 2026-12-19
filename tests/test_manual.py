import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from modo_filme.detector import Player, Result, System
from modo_filme.manual import (curated, parse_list, details, discover_options, merged_profile,
                               check_value, parse_man, safe_dynamic)
from modo_filme.profiles import generate, config_value, Profile
from modo_filme.installer import validate, apply, InstallError, restore

SAMPLE = """
 --volume                         Float (0 to 100) (default: 100)
 --tone-mapping                   Choices: auto bt.2390 spline (default: auto)
 --gpu-extra-option               Flag (default: no)
 --script                         String
 --no-config                      Flag (default: no)
 --old-opt                        alias for something
 --video-test-path                String
Total: 7 options
"""
class Catalog(unittest.TestCase):
    def test_offline(self):
        self.assertGreater(len(curated()), 100)
        options, checked = discover_options([])
        self.assertIn("audio-spdif", options)
        self.assertTrue(options["deband"].editable)
        self.assertEqual(checked, ())
    def test_parse(self):
        values = parse_list(SAMPLE)
        self.assertEqual(len(values), 7)
        self.assertEqual(details(values["tone-mapping"]), (("auto", "bt.2390", "spline"), "auto"))
        self.assertEqual(details(values["gpu-extra-option"]), (("yes", "no"), "no"))
    def test_catalog_availability(self):
        p=Player("native", "native", Path("/tmp/mpv.conf"), ("mpv",))
        with patch("modo_filme.manual.run", side_effect=[Result(0,SAMPLE), Result(1,"no man")]):
            items, confirmed = discover_options([p])
        self.assertEqual(confirmed, ("native",))
        self.assertTrue(items["gpu-extra-option"].editable)
        self.assertFalse(items["script"].editable)
        self.assertFalse(items["no-config"].editable)
        self.assertFalse(items["old-opt"].editable)
        self.assertFalse(items["video-test-path"].editable)
        self.assertFalse(items["deband"].editable)
        self.assertEqual(items["volume"].targets, ("native",))
    def test_no_override_discard(self):
        s=System()
        base=generate(s,"Intel")
        catalog=curated()
        p=merged_profile(base,{"volume":"45","scale":"lanczos"},catalog)
        self.assertEqual(p.options["scale"][0],"lanczos")
        self.assertTrue(p.manual)
        self.assertEqual(base.options["scale"][0],"bilinear")
        self.assertEqual(set(merged_profile(base,{"volume":"45"},catalog,False).options),{"volume"})
    def test_escape(self):
        self.assertEqual(config_value("#aé"),"%4%#aé")
        with self.assertRaises(ValueError): config_value("x\ny")
        with self.assertRaises(ValueError): check_value(curated()["volume"],"42\nscript=test")
    def test_manual_excerpt(self):
        self.assertEqual(parse_man("       --gpu-foo=<yes|no>\n              Enables foo.\n\n")["gpu-foo"],"Enables foo.")
    def test_excluded(self):
        self.assertFalse(safe_dynamic("video-record-file","Flag (default: no)"))
        self.assertFalse(safe_dynamic("gpu-mystery","String"))
        self.assertTrue(safe_dynamic("gpu-mystery","Choices: auto yes no (default: auto)"))

class ManualValidation(unittest.TestCase):
    def test_parser_mode(self):
        with TemporaryDirectory() as d:
            p=Player("fake","native",Path(d)/"mpv.conf",("mpv",))
            profile=Profile("manual",{"volume":("45","Volume")},manual=True)
            with patch("modo_filme.installer.run",return_value=Result(0,SAMPLE)) as runner:
                validate(p,profile)
            self.assertIn("--list-options",runner.call_args.args)
            self.assertNotIn("--idle=once",runner.call_args.args)
    @unittest.skipUnless(shutil.which("mpv"),"MPV não instalado")
    def test_real_mpv(self):
        with TemporaryDirectory() as d:
            p=Player("real","native",Path(d)/"mpv.conf",(shutil.which("mpv"),))
            profile=Profile("manual",{"volume":("45","Volume"),"sub-color":("#ffeeff","Cor")},manual=True)
            apply(p,profile)
            self.assertIn("sub-color=%7%#ffeeff",p.config.read_text())
            with self.assertRaises(InstallError):
                validate(p,Profile("invalid",{"modo-filme-invalid":("yes","inválido")},manual=True))
            restore(p)
            self.assertFalse(p.config.exists())

if __name__=="__main__": unittest.main()
