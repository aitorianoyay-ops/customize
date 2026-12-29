#!/usr/bin/env python3
"""Tests for customize. Run them with:  python3 tests/test_customize.py

They use a throwaway HOME and only run the operations that write files, so your real desktop
is never touched: no gsettings, no reloads, no commands.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import types
import unittest

PROGRAM = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "customize")
TMP = tempfile.TemporaryDirectory(prefix="customize-test-")
HOME = TMP.name
for k in list(os.environ):
    if k.startswith("XDG_") or k in ("WAYLAND_DISPLAY", "DISPLAY", "NIRI_SOCKET", "HYPRLAND_INSTANCE_SIGNATURE", "SWAYSOCK", "I3SOCK", "DBUS_SESSION_BUS_ADDRESS"):
        del os.environ[k]
os.environ["HOME"] = HOME
sys.dont_write_bytecode = True

cz = types.ModuleType("customize")
cz.__file__ = PROGRAM
with open(PROGRAM, encoding="utf-8") as f:
    exec(compile(f.read(), PROGRAM, "exec"), cz.__dict__)
cz.cargar_escritorios()
cz.pantalla.v = (320, 180)          # small wallpapers: faster
FILE_OPS = (cz.Archivo, cz.Bloque, cz.ClaveJson, cz.ClaveToml)


def tree():
    """Every configuration file and its content, without the program's own folder."""
    r = {}
    for d, _, fs in os.walk(HOME):
        if not d.startswith(cz.MIO):
            for f in fs:
                p = os.path.join(d, f)
                with open(p, "rb") as h:
                    r[p] = h.read()
    return r


def state(desktop, style="Neon"):
    s = cz.estado_nuevo(desktop)
    cz.poner_estilo(s, style)
    s["usar"] = dict.fromkeys(cz.SECCIONES, True)
    return s


class ApplyAndUndo(unittest.TestCase):
    def test_every_desktop_goes_back_to_how_it_was(self):
        for rel, text in {".bashrc": "alias ll='ls -l'\n", ".config/kitty/kitty.conf": "font_size 12\n", ".config/sway/config": "set $mod Mod4\n",
                          ".config/i3/config": "set $mod Mod4\n", ".config/niri/config.kdl": "layout {\n    gaps 8\n}\n", ".config/hypr/hyprland.conf": "general {\n}\n"}.items():
            cz.escribir(os.path.join(HOME, rel), text)
        for d in cz.ESCRITORIOS:
            with self.subTest(d):
                before = tree()
                for style in ("Neon", "Paper"):
                    ops = [o for o in cz.ESCRITORIOS[d].plan(state(d, style)) if isinstance(o, FILE_OPS)]
                    self.assertTrue(ops)
                    self.assertEqual([t for r, t in cz.ejecutar(ops, style) if r == "fallo"], [])
                self.assertNotEqual(tree(), before)
                while r := cz.deshacer_ultimo():
                    self.assertEqual(r[1], [])
                self.assertEqual(tree(), before)

    def test_failed_undo_keeps_the_backup(self):
        bad = HOME + "/bad.json"
        cz.escribir(bad, "{}")
        cz.ejecutar([cz.ClaveJson(bad, "a", 1)], "x")
        cz.escribir(bad, "{broken")
        backup = cz.historial()[-1]
        self.assertTrue(cz.deshacer_ultimo()[1])
        self.assertTrue(os.path.exists(backup + ".failed"))
        self.assertIsNone(cz.deshacer_ultimo())

    def test_damaged_backup_does_not_crash(self):
        cz.escribir(cz.MIO + "/history/20000101-000000-000000.json", "{broken")
        self.assertTrue(cz.deshacer_ultimo()[1])
        self.assertIsNone(cz.deshacer_ultimo())


class SharedCodes(unittest.TestCase):
    """A code pasted from someone else can only bring looks, never commands."""
    PAYLOADS = ("]==] EVIL --[==[", "]] EVIL", '"\nEVIL\n"', "';EVIL;'", "${exec EVIL}", "}EVIL{", "`EVIL`", '\\"EVIL')

    def poison(self, x, p):
        if isinstance(x, dict):
            return {k: v if k in ("tipo", "fuente", "ancla", "marco", "color") else self.poison(v, p) for k, v in x.items()}
        return [self.poison(v, p) for v in x] if isinstance(x, list) else p if isinstance(x, str) else x

    def test_nothing_escapes(self):
        s = state("i3")
        s["widgets"] = [cz.widget(t) for t in cz.TIPOS_WIDGET] + [cz.creado(n) for n in cz.PLANTILLAS]
        for p in self.PAYLOADS:
            code = json.dumps(self.poison(s, p))
            for d in cz.ESCRITORIOS:
                clean = cz.depurar(json.loads(code), d)
                clean["usar"] = dict.fromkeys(cz.SECCIONES, True)
                self.assertEqual(clean["extra"], {"aplicar": "", "iniciar": ""})
                for op in cz.ESCRITORIOS[d].plan(clean, False):
                    for t in vars(op).values():
                        if isinstance(t, str) and "EVIL" in t:
                            with self.subTest(desktop=d, payload=p):
                                self.contained(t)

    def contained(self, t):
        if "conky.text" not in t:
            json.loads(t)           # everywhere else free text may only appear as a JSON string
            return
        o = re.search(r"conky\.text = \[(=*)\[", t)
        end = f"]{o[1]}]"
        self.assertEqual(t[t.index(end, o.end()):].strip(), end)
        self.assertNotIn("${exec EVIL", t.replace("$$", ""))


class CommandLine(unittest.TestCase):
    def run_it(self, *a):
        return subprocess.run([sys.executable, PROGRAM, *a], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30)

    def test_messages_and_exit_codes(self):
        for args, code in ((["--help"], 0), (["--profiles"], 0), (["--undo"], 0), ([], 2), (["--desktop", "nope"], 2), (["--desktop", "niri", "--profile", "nope"], 1), (["--desktop", "niri", "--nope"], 2)):
            with self.subTest(args):
                r = self.run_it(*args)
                self.assertEqual(r.returncode, code, r.stderr)
                self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
