#!/usr/bin/env python3
"""Terminalausgabe (stdin, mit ANSI-Farben) als SVG: money --demo --breite 230 --farbe | python werkzeuge/bild.py > bilder/demo.svg"""
import html
import re
import sys

B, H = 8.43, 18
FG = {"30": "#111", "37": "#c9d1d9", "90": "#6e7681", "91": "#ff7b72", "92": "#56d364", "93": "#e3b341", "95": "#d2a8ff", "96": "#76e3ea", "97": "#fff"}


def xterm(n):
    if n < 16:
        return "#888"
    if n >= 232:
        return "#" + f"{8 + (n - 232) * 10:02x}" * 3
    n -= 16
    return "#" + "".join(f"{0 if x == 0 else 55 + 40 * x:02x}" for x in (n // 36, n // 6 % 6, n % 6))


zeilen = sys.stdin.read().rstrip("\n").split("\n")
out, breit = [], 0
for i, z in enumerate(zeilen):
    x, fg, bg, fett = 0, "#c9d1d9", None, False
    for teil in re.split(r"(\033\[[0-9;]*m)", z):
        if m := re.fullmatch(r"\033\[([0-9;]*)m", teil):
            c = m[1]
            if c == "0":
                fg, bg, fett = "#c9d1d9", None, False
            if t := re.search(r"48;5;(\d+)", c):
                bg, c = xterm(int(t[1])), c.replace(t[0], "")
            for p in filter(None, c.split(";")):
                fett |= p == "1"
                fg = FG.get(p, fg)
                bg = "#ffffff" if p == "107" else bg
            continue
        if bg and teil:
            out.append(f'<rect x="{x * B + 12:.1f}" y="{i * H + 13}" width="{len(teil) * B:.1f}" height="{H - 1}" fill="{bg}"/>')
        for w in re.finditer(r"[━─]+|│", teil):  # Linien als Form, sonst staucht eine Ersatzschrift den Text
            lx, ly = (x + w.start()) * B + 12, i * H + 13
            form = (f'x="{lx + B / 2:.1f}" y="{ly - 1}" width="1" height="{H}"' if w[0] == "│"
                    else f'x="{lx:.1f}" y="{ly + 8}" width="{len(w[0]) * B:.1f}" height="{2 if w[0][0] == "━" else 1}"')
            out.append(f'<rect {form} fill="{fg}"/>')
        for w in re.finditer(r"[^\s━─│]+(?: [^\s━─│]+)*", teil):
            out.append(f'<text x="{(x + w.start()) * B + 12:.1f}" y="{i * H + 26}" fill="{fg}" textLength="{len(w[0]) * B:.1f}"'
                       + (' font-weight="bold"' if fett else "") + f">{html.escape(w[0])}</text>")
        x += len(teil)
    breit = max(breit, x)
w, h = breit * B + 24, len(zeilen) * H + 28
print(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} {h}" width="{w:.0f}" height="{h}" font-family="Menlo,Consolas,DejaVu Sans Mono,monospace" font-size="14">'
      f'<rect width="100%" height="100%" rx="8" fill="#0d1117"/>' + "".join(out) + "</svg>")
