"""Tests for the RudramOS icon theme (tools/make-icons.py and the files it wrote).

Run: python -m unittest discover -s tests -p "test_*.py"
"""

import configparser
import glob
import importlib.util
import os
import re
import unittest
import xml.etree.ElementTree as ET

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
spec = importlib.util.spec_from_file_location("make_icons", os.path.join(ROOT, "tools/make-icons.py"))
icons = importlib.util.module_from_spec(spec)
spec.loader.exec_module(icons)


class IconTests(unittest.TestCase):
    def setUp(self):
        self.files = icons.build()

    def test_committed_files_are_the_generated_ones(self):
        on_disk = {os.path.relpath(p, icons.THEME).replace(os.sep, "/")
                   for p in glob.glob(os.path.join(icons.THEME, "**", "*.*"), recursive=True)}
        self.assertEqual(on_disk, set(self.files), "run: python3 tools/make-icons.py")
        for path, text in self.files.items():
            with open(os.path.join(icons.THEME, path), encoding="utf-8") as f:
                self.assertEqual(f.read(), text, path)

    def test_every_svg_parses(self):
        for path, text in self.files.items():
            if path.endswith(".svg"):
                self.assertEqual(ET.fromstring(text).get("viewBox"), "0 0 64 64", path)

    def test_index_lists_every_folder(self):
        c = configparser.ConfigParser()
        c.read_string(self.files["index.theme"])
        listed = set(c["Icon Theme"]["Directories"].split(","))
        self.assertEqual(listed, {os.path.dirname(p) for p in self.files if p.endswith(".svg")})
        self.assertTrue(all(d in c for d in listed))

    def test_our_own_apps_and_the_usual_folders_are_covered(self):
        for path in glob.glob(os.path.join(ROOT, "system_files/usr/share/applications/*.desktop")):
            with open(path, encoding="utf-8") as f:
                name = re.search(r"^Icon=(.+)$", f.read(), re.M).group(1).strip()
            if name != "rudramos-logo":  # the emblem stays
                self.assertIn(f"scalable/apps/{name}.svg", self.files, path)
        self.assertIn("scalable/apps/pc-cleaner.svg", self.files)
        for n in ("folder", "user-home", "folder-documents", "folder-download", "folder-music", "folder-pictures",
                  "folder-videos", "user-trash", "user-trash-full"):
            self.assertIn(f"scalable/places/{n}.svg", self.files)

    def test_no_name_has_two_drawings(self):
        names = [n for group in icons.APPS.values() for n in group]
        # also not differing only in case: Windows checkouts can't hold both
        self.assertEqual(len(names), len({n.lower() for n in names}))


if __name__ == "__main__":
    unittest.main()
