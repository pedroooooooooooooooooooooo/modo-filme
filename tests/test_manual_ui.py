import os
import unittest
import tkinter as tk
from modo_filme.detector import System
from modo_filme.profiles import generate
from modo_filme.manual_ui import ManualPage

@unittest.skipUnless(os.environ.get("DISPLAY"), "sem servidor gráfico")
class ManualUI(unittest.TestCase):
    def test_select_filter_and_profile(self):
        root=tk.Tk()
        self.addCleanup(root.destroy)
        calls=[]
        base=generate(System(),"Intel")
        page=ManualPage(root,lambda:calls.append(True),lambda:base)
        page.pack(fill="both",expand=True)
        root.update()
        page.search.set("deband")
        root.update()
        self.assertTrue(page.tree.exists("deband"))
        page.tree.selection_set("deband")
        page.show_detail()
        page.edit.set("yes")
        page.save_value()
        self.assertEqual(page.profile(base).options["deband"][0],"yes")
        page.use_base.set(False)
        self.assertEqual(set(page.profile(base).options),{"deband"})
        page.remove_value()
        self.assertEqual(page.profile(base).options,{})
