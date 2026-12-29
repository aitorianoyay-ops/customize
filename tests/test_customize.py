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


class MyTerminalTests(unittest.TestCase):
    def plan(self, s):
        return [o for o in cz.mt_plan(s) if isinstance(o, FILE_OPS)]

    def apply(self, ops):
        self.assertEqual([t for r, t in cz.ejecutar(ops, "MyTerminal") if r == "fallo"], [])

    def full(self, style):
        s = cz.mt_estado("niri")
        cz.mt_poner_estilo(s, style)
        s["usar"] = dict.fromkeys(cz.MT_SECCIONES, True)
        s["teclas"] = [dict(x) for x in cz.MT_TECLAS]
        s["shell"]["utiles"] = list(cz.MT_UTILES)
        s["shell"]["alias"] = [{"nombre": "hi", "orden": "echo 'it'\"'\"'s' $HOME"}]
        s["saludo"].update(nota="don't `forget` $(this)", frase=True, info=True, hola=True)
        return s

    def test_styles_apply_and_undo_next_to_customize(self):
        cz.escribir(HOME + "/.bashrc", "alias ll='ls -l'\n")
        before = tree()
        self.apply([o for o in cz.ESCRITORIOS["niri"].plan(state("niri")) if isinstance(o, FILE_OPS)])
        only_customize = tree()
        for style in cz.MT_ESTILOS:
            with self.subTest(style):
                self.apply(self.plan(self.full(style)))
                self.assertNotEqual(tree(), only_customize)
                self.assertEqual(cz.deshacer_ultimo()[1], [])
                self.assertEqual(tree(), only_customize)
        self.assertEqual(cz.deshacer_ultimo()[1], [])
        self.assertEqual(tree(), before)

    def test_shells_accept_what_is_written(self):
        for style in ("Neon", "Arcade", "Developer"):
            self.apply(self.plan(self.full(style)))
            for shell, files in (("sh", ("welcome-niri.sh",)), ("bash", ("shell-niri.sh", "welcome-niri.sh")), ("zsh", ("shell-niri.sh",)), ("fish", ("shell-niri.fish",))):
                for f in files if cz.shutil.which(shell) else ():
                    with self.subTest(style=style, shell=shell):
                        r = subprocess.run([shell, "-n", f"{cz.MT}/{f}"], capture_output=True, text=True)
                        self.assertEqual((r.returncode, r.stderr), (0, ""))
            r = subprocess.run(["bash", "--norc", "-ic", f'. "{cz.MT}/shell-niri.sh"\nhi'], capture_output=True, text=True, stdin=subprocess.DEVNULL)
            self.assertEqual(r.stdout.splitlines()[-1:], [f"it's {HOME}"], r.stderr)
            self.assertIn("`forget` $(this)", subprocess.run(["sh", cz.MT + "/welcome-niri.sh"], capture_output=True, text=True).stdout)
            cz.deshacer_ultimo()

    def test_prompts_are_valid_toml(self):
        import tomllib
        s = self.full("Neon")
        for name, prompt in cz.MT_PROMPTS.items():
            for shape in cz.MT_FORMAS:
                for lines in (1, 2):
                    pieces = [cz.trozo_prompt(t, "acento", side, 'a[b]$(c)\\"') for t in cz.MT_PIEZAS for side in ("left", "right")]
                    s["prompt"] = {**prompt, "forma": shape, "lineas": lines, "piezas": pieces, "simbolo": '$[x]\\"'}
                    with self.subTest(name, shape=shape, lines=lines):
                        self.assertIn("character", tomllib.loads(cz.mt_starship(s)))

    def test_every_step_draws_without_hd(self):
        ui = cz.MyTerminal("niri")
        for name in cz.MT_ESTILOS:
            cz.mt_poner_estilo(ui.s, name)
            for ui.paso in range(len(ui.PASOS)):
                self.assertTrue(ui.items())
                for mode in ("", "estilo", "colores", "prompt", "saludo", "shell"):
                    cz.mt_celdas(cz.Lienzo(90, 40, "#000000"), 0, 0, 80, 30, ui.s, mode, None)


class CommandLine(unittest.TestCase):
    def run_it(self, *a):
        return subprocess.run([sys.executable, PROGRAM, *a], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30)

    def test_messages_and_exit_codes(self):
        for args, code in ((["--help"], 0), (["--profiles"], 0), (["--undo"], 0), ([], 2), (["--desktop", "nope"], 2), (["--desktop", "niri", "--profile", "nope"], 1), (["--desktop", "niri", "--nope"], 2),
                           (["--MT"], 2), (["--MT", "--profiles"], 0), (["--desktop", "niri", "--MT", "--preview"], 0), (["--desktop", "niri", "--mt", "--style", "nope"], 1), (["--MT", "--profile", "nope"], 1), (["--MT", "--nope"], 2)):
            with self.subTest(args):
                r = self.run_it(*args)
                self.assertEqual(r.returncode, code, r.stderr)
                self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
