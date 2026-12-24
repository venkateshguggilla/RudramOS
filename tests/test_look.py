"""Tests for pcos-look (switching between the Trishul and Classic looks) with a fake dconf.

Run: python -m unittest discover -s tests -p "test_*.py"
"""

import configparser
import importlib.machinery
import importlib.util
import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "system_files")
loader = importlib.machinery.SourceFileLoader("pcos_look", os.path.join(ROOT, "usr/bin/pcos-look"))
spec = importlib.util.spec_from_loader("pcos_look", loader)
look = importlib.util.module_from_spec(spec)
loader.exec_module(look)

FONT = "/org/gnome/desktop/interface/font-name"
ICONS = "/org/gnome/desktop/interface/icon-theme"
DOCK = "/org/gnome/shell/extensions/dash-to-dock/dock-position"


class FakeDconf:
    """The system defaults are Trishul; `user` holds what this user changed."""

    def __init__(self, user=None, fail=False):
        self.user, self.fail, self.calls = dict(user or {}), fail, []

    def __call__(self, argv):
        self.calls.append(argv)
        if self.fail:
            raise OSError("dconf: not found")
        if argv[0] != "dconf":
            return ""
        op, key = argv[1], argv[2]
        if op == "read":
            value = self.user.get(key, look.LOOKS["trishul"].get(key, ""))
            # the real one prints doubles in full: 0.8 comes back as 0.80000000000000004
            return ("0.80000000000000004" if value == "0.8" else value) + "\n"
        if op == "write":
            self.user[key] = argv[3]
        elif op == "reset":
            self.user.pop(key, None)
        return ""


class LookTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.css = os.path.join(self.dir.name, "gtk-4.0", "gtk.css")
        look.SOURCE = os.path.join(ROOT, "usr/share/pcos/looks/trishul/gtk.css")

    def run_look(self, cmd, dconf):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = look.main([cmd], run=dconf, config=self.dir.name)
        return code, out.getvalue().strip(), err.getvalue()

    def test_default_is_trishul(self):
        self.assertEqual(self.run_look("status", FakeDconf())[:2], (0, "trishul"))

    def test_classic_and_back(self):
        d = FakeDconf()
        self.assertEqual(self.run_look("login", d)[0], 0)
        self.assertTrue(os.path.exists(self.css))
        self.assertEqual(self.run_look("classic", d)[0], 0)
        self.assertEqual(d.user, look.LOOKS["classic"])
        self.assertFalse(os.path.exists(self.css))
        self.assertEqual(self.run_look("status", d)[1], "classic")
        self.assertEqual(self.run_look("trishul", d)[0], 0)
        self.assertEqual(d.user, {})  # back to the system defaults, so later updates reach this user
        self.assertTrue(os.path.exists(self.css))

    def test_choices_made_by_the_user_are_kept(self):
        d = FakeDconf({FONT: "'Comic Neue 12'", ICONS: "'Papirus'"})
        for cmd in ("classic", "trishul", "login"):
            self.assertEqual(self.run_look(cmd, d)[0], 0)
            self.assertEqual((d.user[FONT], d.user[ICONS]), ("'Comic Neue 12'", "'Papirus'"))
        self.assertNotIn(DOCK, d.user)

    def test_own_gtk_css_is_never_touched(self):
        os.makedirs(os.path.dirname(self.css))
        with open(self.css, "w") as f:
            f.write("window { color: red }")
        for cmd in ("login", "classic", "trishul"):
            self.run_look(cmd, FakeDconf())
            with open(self.css) as f:
                self.assertEqual(f.read(), "window { color: red }")

    @unittest.skipIf(os.name == "nt", "symlinks need extra rights on Windows")
    def test_symlinked_gtk_css_is_never_touched(self):
        target = os.path.join(self.dir.name, "theme.css")
        with open(target, "w") as f:
            f.write(look.MARKER)  # even one that looks like ours
        os.makedirs(os.path.dirname(self.css))
        os.symlink(target, self.css)
        self.run_look("classic", FakeDconf())
        self.assertTrue(os.path.islink(self.css) and os.path.exists(target))

    def test_login_updates_our_own_file_but_not_in_classic(self):
        os.makedirs(os.path.dirname(self.css))
        with open(self.css, "w") as f:
            f.write(look.MARKER + " old version */")
        self.run_look("login", FakeDconf())
        with open(self.css, encoding="utf-8") as a, open(look.SOURCE, encoding="utf-8") as b:
            self.assertEqual(a.read(), b.read())
        self.run_look("login", FakeDconf(look.LOOKS["classic"]))
        self.assertFalse(os.path.exists(self.css))

    def test_failures_are_reported(self):
        code, _out, err = self.run_look("classic", FakeDconf(fail=True))
        self.assertEqual(code, 1)
        self.assertIn("dconf", err)
        self.assertEqual(self.run_look("sideways", FakeDconf())[0], 2)

    def test_shipped_css_starts_with_the_marker(self):
        with open(look.SOURCE, encoding="utf-8") as f:
            self.assertTrue(f.read().startswith(look.MARKER))

    def test_system_defaults_are_the_trishul_values(self):
        c = configparser.ConfigParser(comment_prefixes=("#",), interpolation=None)
        c.optionxform = str
        c.read(os.path.join(ROOT, "etc/dconf/db/distro.d/zz9-rudramos-look"), encoding="utf-8")
        for key, value in look.LOOKS["trishul"].items():
            folder, name = key.strip("/").rsplit("/", 1)
            self.assertEqual(c[folder][name], value, key)
        self.assertEqual(look.LOOKS["trishul"].keys(), look.LOOKS["classic"].keys())


if __name__ == "__main__":
    unittest.main()
