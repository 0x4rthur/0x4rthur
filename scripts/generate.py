"""Gera os cards neofetch animados (dark/light) do perfil 0x4rthur.

Uso local:   python scripts/generate.py
No Actions:  roda diariamente e atualiza as estatísticas via GraphQL.
Edite INFO abaixo para trocar os textos.
"""
import json
import math
import os
import random
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
USER = "0x4rthur"

# ---------------------------------------------------------------- conteúdo
HEADER = "arthur@chequer"
INFO = [
    ("Role", "InfoSec Analyst · GRC & BI"),
    ("Company", "RHI Magnesita"),
    ("Location", "Brazil"),
    ("Uptime.Security", "3+ years"),
    ("Education", "MBA · AI, Data Science & Big Data"),
    None,
    ("Languages.Code", "TypeScript, Python, JavaScript"),
    ("Languages.Real", "Portuguese, English"),
    ("Stack", "React, Tauri, Vite, Tailwind, Power BI"),
    None,
    ("Building", "chordfier · imprompt · textvision"),
    ("Hobbies", "Game dev (Unreal, Blender), music"),
    ("Contact", None),
    ("Web", "arthurchequer.com"),
    ("GitHub", "github.com/0x4rthur"),
    ("Stats", None),
    ("STATS", None),
]
DEFAULT_STATS = {"repos": 15, "stars": 11, "followers": 2, "contrib": 2332}

# ---------------------------------------------------------------- layout
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
FS = 11            # px do ASCII
CW = FS * 0.6      # largura do caractere
LH = 12            # altura de linha do ASCII
COLS, ROWS = 58, 31
IFS, ILH = 14, 20.5  # fonte/linha do painel de info
ICW = IFS * 0.6
INFO_W = 54        # largura (em caracteres) das linhas de info
FRAMES, FRAME_DUR = 18, 0.11
RAMP = " .,:-=+*%#@"

W = 1000
TOP = 44
H = TOP + 10 + 20 * 20.5 + 40   # 19 linhas de info + prompt
ASC_X, ASC_Y = 30, TOP + 52
INFO_X = ASC_X + COLS * CW + 36

THEMES = {
    "dark": dict(bg="#0d1117", border="#30363d", bar="#161b22", title="#8b949e",
                 key="#58a6ff", dots="#30363d", val="#e6edf3", head="#79c0ff",
                 prompt="#3fb950", g1="#1e3a8a", g2="#3b82f6", g3="#bfdbfe"),
    "light": dict(bg="#ffffff", border="#d0d7de", bar="#f6f8fa", title="#57606a",
                  key="#0550ae", dots="#d0d7de", val="#1f2328", head="#0969da",
                  prompt="#1a7f37", g1="#93c5fd", g2="#2563eb", g3="#172554"),
}


def fetch_stats():
    token = os.environ.get("GH_STATS_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        return DEFAULT_STATS
    q = """query($l:String!){user(login:$l){followers{totalCount}
      repositories(ownerAffiliations:OWNER,privacy:PUBLIC,first:100){totalCount nodes{stargazerCount}}
      contributionsCollection{contributionCalendar{totalContributions}}}}"""
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": q, "variables": {"l": USER}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"})
    try:
        u = json.load(urllib.request.urlopen(req, timeout=20))["data"]["user"]
        return {
            "repos": u["repositories"]["totalCount"],
            "stars": sum(n["stargazerCount"] for n in u["repositories"]["nodes"]),
            "followers": u["followers"]["totalCount"],
            "contrib": u["contributionsCollection"]["contributionCalendar"]["totalContributions"],
        }
    except Exception as e:  # mantém o card funcionando mesmo se a API falhar
        print("stats fallback:", e)
        return DEFAULT_STATS


# ---------------------------------------------------------------- ASCII
def ascii_frames():
    img = Image.open(ROOT / "assets" / "avatar.png").convert("L")
    img = img.resize((COLS, ROWS), Image.LANCZOS)
    px = [[img.getpixel((x, y)) / 255 for x in range(COLS)] for y in range(ROWS)]
    rnd = random.Random(7)
    frames = []
    for f in range(FRAMES):
        pos = -0.35 + 1.7 * f / FRAMES          # faixa de luz diagonal
        lines = []
        for y in range(ROWS):
            row = []
            for x in range(COLS):
                v = px[y][x]
                if v < 0.06:
                    row.append(" ")
                    continue
                p = (x / COLS * 0.6 + y / ROWS * 0.4)
                v = v * 1.15 + 0.45 * math.exp(-((p - pos) ** 2) / 0.006) + rnd.uniform(-0.05, 0.05)
                v = min(max(v, 0.08), 1)
                row.append(RAMP[min(len(RAMP) - 1, int(v * (len(RAMP) - 1) + 0.5))])
            lines.append("".join(row).rstrip().replace(" ", "\u00a0"))
        frames.append(lines)
    return frames


def info_lines(stats):
    out = [("head", HEADER + " " + "─" * (INFO_W - len(HEADER) - 1))]
    for item in INFO:
        if item is None:
            out.append(("blank", ""))
        elif item[0] == "STATS":
            out.append(("kv", (". ", "Repos", "", f"{stats['repos']}  |  Stars {stats['stars']}")))
            out.append(("kv", (". ", "Followers", "", f"{stats['followers']}  |  Contribs {stats['contrib']:,}")))
        elif item[1] is None:
            out.append(("sec", "- " + item[0] + " " + "─" * (INFO_W - len(item[0]) - 3)))
        else:
            k, v = item
            dots = INFO_W - 2 - len(k) - 2 - len(v) - 1
            out.append(("kv", (". ", k, " " + "." * max(dots, 2) + " ", v)))
    return out


def build(theme, stats, frames):
    t = THEMES[theme]
    s = []
    a = s.append
    a(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
      f'font-family="{FONT}" role="img" aria-label="{USER} — neofetch">')
    a(f'<defs><linearGradient id="g" x1="0" y1="{ASC_Y}" x2="0" y2="{ASC_Y + ROWS * LH}" gradientUnits="userSpaceOnUse">'
      f'<stop offset="0" stop-color="{t["g3"]}"/><stop offset=".55" stop-color="{t["g2"]}"/>'
      f'<stop offset="1" stop-color="{t["g1"]}"/></linearGradient>')
    a(f'<clipPath id="reveal"><rect x="0" y="{ASC_Y - 12}" width="{W}" height="0">'
      f'<animate attributeName="height" from="0" to="{ROWS * LH + 14}" begin=".2s" dur="1.4s" fill="freeze"/></rect></clipPath>')
    # clips de digitação
    lines = info_lines(stats)
    t0 = 1.1
    for i, _ in enumerate(lines):
        b = t0 + i * 0.13
        a(f'<clipPath id="c{i}"><rect x="{INFO_X - 2}" y="{TOP + 10 + i * ILH}" height="{ILH}" width="0">'
          f'<animate attributeName="width" from="0" to="{INFO_W * ICW + 10}" begin="{b:.2f}s" dur=".35s" fill="freeze"/></rect></clipPath>')
    a('</defs>')
    # janela
    a(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="10" fill="{t["bg"]}" stroke="{t["border"]}"/>')
    a(f'<path d="M.5 30V10.5a10 10 0 0 1 10-10h{W - 21}a10 10 0 0 1 10 10V30z" fill="{t["bar"]}"/>')
    a(f'<line x1="0" y1="30" x2="{W}" y2="30" stroke="{t["border"]}"/>')
    for j, c in enumerate(("#ff5f57", "#febc2e", "#28c840")):
        a(f'<circle cx="{18 + j * 18}" cy="15.5" r="5.5" fill="{c}"/>')
    a(f'<text x="{W / 2}" y="20" text-anchor="middle" font-size="12" fill="{t["title"]}">{USER}@github: ~</text>')
    # ASCII animado
    a(f'<g clip-path="url(#reveal)" font-size="{FS}" fill="url(#g)" xml:space="preserve">')
    n = len(frames)
    total = n * FRAME_DUR
    for f, fr in enumerate(frames):
        kt = sorted({0, f / n, (f + 1) / n, 1})
        vals = ["1" if k == f / n else "0" for k in kt]
        if f == n - 1:
            vals[-1] = "0"
        a(f'<g opacity="{1 if f == 0 else 0}"><animate attributeName="opacity" calcMode="discrete" '
          f'keyTimes="{";".join(f"{k:.4f}" for k in kt)}" values="{";".join(vals)}" '
          f'dur="{total:.2f}s" repeatCount="indefinite"/><text>')
        for y, line in enumerate(fr):
            if line:
                a(f'<tspan x="{ASC_X}" y="{ASC_Y + y * LH}">{escape(line)}</tspan>')
        a('</text></g>')
    a('</g>')
    # painel de info
    a(f'<g font-size="{IFS}" xml:space="preserve">')
    for i, (kind, data) in enumerate(lines):
        y = TOP + 10 + i * ILH + ILH * 0.72
        cp = f'clip-path="url(#c{i})"'
        if kind == "head":
            a(f'<text x="{INFO_X}" y="{y:.1f}" {cp} fill="{t["head"]}" font-weight="700">{escape(data)}</text>')
        elif kind == "sec":
            a(f'<text x="{INFO_X}" y="{y:.1f}" {cp} fill="{t["head"]}">{escape(data)}</text>')
        elif kind == "kv":
            p, k, d, v = data
            a(f'<text x="{INFO_X}" y="{y:.1f}" {cp}><tspan fill="{t["dots"]}">{p}</tspan>'
              f'<tspan fill="{t["key"]}">{escape(k)}</tspan><tspan fill="{t["key"]}">:</tspan>'
              f'<tspan fill="{t["dots"]}">{escape(d) if d else " "}</tspan>'
              f'<tspan fill="{t["val"]}">{escape(v)}</tspan></text>')
    # prompt final com cursor piscando
    yp = TOP + 10 + len(lines) * ILH + ILH * 0.72 + 6
    bp = t0 + len(lines) * 0.13 + 0.3
    a(f'<g opacity="0"><set attributeName="opacity" to="1" begin="{bp:.2f}s" fill="freeze"/>'
      f'<text x="{INFO_X}" y="{yp:.1f}" fill="{t["prompt"]}">❯</text>'
      f'<rect x="{INFO_X + ICW * 2}" y="{yp - IFS + 2:.1f}" width="{ICW:.1f}" height="{IFS + 2}" fill="{t["val"]}">'
      f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;.5;.5;1" dur="1.1s" repeatCount="indefinite"/></rect></g>')
    a('</g></svg>')
    return "\n".join(s)


if __name__ == "__main__":
    stats = fetch_stats()
    frames = ascii_frames()
    for th in THEMES:
        (ROOT / "assets" / f"neofetch-{th}.svg").write_text(build(th, stats, frames), encoding="utf-8")
    print("ok", stats)
