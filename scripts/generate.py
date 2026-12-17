"""Gera os cards neofetch animados (dark/light) do perfil 0x4rthur.

Uso local:   python scripts/generate.py
No Actions:  roda quando o script ou o avatar mudam.
Edite INFO abaixo para trocar os textos.
"""
import math
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
USER = "0x4rthur"

# ---------------------------------------------------------------- conteúdo
HEADER = "arthur@chequer"
INFO = [
    ("Role", "Information Security Analyst - GRC"),
    ("Location", "Brazil"),
    ("Uptime.Security", "3+ years"),
    ("Education", "MBA · AI, Data Science & Big Data"),
    None,
    ("Languages.Code", "TypeScript, Python, JavaScript"),
    ("Languages.Real", "Portuguese, English"),
    ("Stack", "React, Tailwind, Vite"),
    None,
    ("Building", "Chordfier - Imprompt"),
    ("Contact", None),
    ("Web", "arthurchequer.com"),
    ("GitHub", "github.com/0x4rthur"),
]

# ---------------------------------------------------------------- layout
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
FS = 11            # px do ASCII
CW = FS * 0.6      # largura do caractere
LH = 12            # altura de linha do ASCII
COLS, ROWS = 58, 31
IFS, ILH = 14, 20.5  # fonte/linha do painel de info
ICW = IFS * 0.6
INFO_W = 54        # largura (em caracteres) das linhas de info
FPS = 20           # quadros por segundo da animação da cabeça
PERIOD = 10        # segundos de um ciclo (esquerda -> direita -> esquerda)
RAMP = " .,:-=+*%#@"

W = 1000
TOP = 44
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


# ---------------------------------------------------------------- ASCII
# Só a cabeça e o pescoço giram; ombros e peito ficam parados.
# Pose "olhando à esquerda" = avatar original; "olhando à direita" = espelho.
# Entre as duas, a silhueta de cada linha é interpolada (o contorno iluminado
# continua na borda) e o interior desliza na direção do giro.
SHIFT = 0.16                  # quanto o interior do rosto desliza no giro
SUB = 3                       # subamostras por célula (por eixo)


def _smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * t * (10 - 15 * t + 6 * t * t)


def _head_weight(y):          # cabeça gira inteira, pescoço parcial, corpo nada
    if y < 215:
        return 1.0
    if y > 262:
        return 0.0
    return _smooth((262 - y) / 47)


def _spans(g, w, h, thr=0.1):
    raw = []
    for row in g:
        xs = [x for x in range(w) if row[x] > thr]
        raw.append((xs[0], xs[-1]) if xs else None)
    out = []                  # suaviza as bordas entre linhas vizinhas
    for y in range(h):
        near = [raw[j] for j in range(max(0, y - 2), min(h, y + 3)) if raw[j]]
        if not raw[y] or not near:
            out.append(None)
        else:
            out.append((sum(n[0] for n in near) / len(near), sum(n[1] for n in near) / len(near)))
    return out


def _load():
    img = Image.open(ROOT / "assets" / "avatar.png").convert("L")
    w, h = img.size
    px = img.tobytes()
    grid = [[px[y * w + x] / 255 for x in range(w)] for y in range(h)]
    mirror = [row[::-1] for row in grid]
    spans = _spans(grid, w, h)
    mspans = [(w - 1 - sp[1], w - 1 - sp[0]) if sp else None for sp in spans]
    return grid, mirror, spans, mspans, w, h


def _bilinear(g, x, y, w, h):
    if x < 0 or y < 0 or x >= w - 1 or y >= h - 1:
        return 0.0
    x0, y0 = int(x), int(y)
    fx, fy = x - x0, y - y0
    r0, r1 = g[y0], g[y0 + 1]
    return (r0[x0] * (1 - fx) + r0[x0 + 1] * fx) * (1 - fy) + (r1[x0] * (1 - fx) + r1[x0 + 1] * fx) * fy


def render_pose(src, yaw):
    """yaw: -1 = olhando à esquerda (original), +1 = olhando à direita."""
    grid, mirror, spans, mspans, w, h = src
    lines = []
    for cy in range(ROWS):
        row = []
        for cx in range(COLS):
            tot = 0.0
            for j in range(SUB):
                y = (cy + (j + 0.5) / SUB) / ROWS * h
                yi = int(y + 0.5)
                if not 0 <= yi < h or not spans[yi]:
                    continue
                g = (yaw + 1) / 2 * _head_weight(y)   # progresso do giro nesta altura
                m = _smooth((g - 0.3) / 0.4)          # peso da fonte espelhada
                (l0, r0), (l1, r1) = spans[yi], mspans[yi]
                lt, rt = l0 + (l1 - l0) * g, r0 + (r1 - r0) * g
                for i in range(SUB):
                    x = (cx + (i + 0.5) / SUB) / COLS * w
                    u = (x - lt) / (rt - lt)
                    if not -0.02 <= u <= 1.02:
                        continue
                    bump = math.sin(math.pi * min(max(u, 0), 1))
                    v = 0.0
                    if m < 1:
                        us = u - SHIFT * g * bump
                        v += (1 - m) * _bilinear(grid, l0 + us * (r0 - l0), y, w, h)
                    if m > 0:
                        us = u + SHIFT * (1 - g) * bump
                        v += m * _bilinear(mirror, l1 + us * (r1 - l1), y, w, h)
                    tot += v
            v = tot / (SUB * SUB)
            if v < 0.06:
                row.append(" ")
                continue
            v = min(max(v * 1.15, 0.08), 1)
            row.append(RAMP[min(len(RAMP) - 1, int(v * (len(RAMP) - 1) + 0.5))])
        lines.append("".join(row).rstrip().replace(" ", "\u00a0"))
    return lines


def ascii_animation():
    """Pêndulo contínuo esquerda <-> direita, amostrado em FPS.

    Retorna (linhas estáticas, frames das linhas que mexem, sequência).
    A ida e a volta reaproveitam os mesmos frames.
    """
    src = _load()
    n = PERIOD * FPS
    frames, index, seq = [], {}, []
    for f in range(n):
        yaw = -math.cos(2 * math.pi * f / n)
        key = round(yaw, 6)
        if key not in index:
            index[key] = len(frames)
            frames.append(render_pose(src, yaw))
        seq.append(index[key])
    # linhas que nunca mudam (corpo) viram texto fixo, fora da animação
    static = [all(fr[y] == frames[0][y] for fr in frames) for y in range(ROWS)]
    return static, frames, seq


def _timeline(seq, idx):
    """keyTimes/values discretos de opacidade para o frame idx."""
    n = len(seq)
    kt, vals, prev = [], [], None
    for i, f in enumerate(seq):
        on = "1" if f == idx else "0"
        if on != prev:
            kt.append(i / n)
            vals.append(on)
            prev = on
    return ";".join(f"{k:.4f}" for k in kt), ";".join(vals)


def info_lines():
    out = [("head", HEADER + " " + "─" * (INFO_W - len(HEADER) - 1))]
    for item in INFO:
        if item is None:
            out.append(("blank", ""))
        elif item[1] is None:
            out.append(("sec", "- " + item[0] + " " + "─" * (INFO_W - len(item[0]) - 3)))
        else:
            k, v = item
            dots = INFO_W - 2 - len(k) - 2 - len(v) - 1
            out.append(("kv", (". ", k, " " + "." * max(dots, 2) + " ", v)))
    return out


def build(theme, anim):
    t = THEMES[theme]
    lines = info_lines()
    H = round(max(ASC_Y + ROWS * LH + 24, TOP + 10 + (len(lines) + 1) * ILH + 40))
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
    # ASCII: corpo fixo + cabeça/pescoço trocando de frame (sem crossfade)
    static, frames, seq = anim
    a(f'<g clip-path="url(#reveal)" font-size="{FS}" fill="url(#g)" xml:space="preserve">')
    a('<text>')
    for y, line in enumerate(frames[0]):
        if static[y] and line:
            a(f'<tspan x="{ASC_X}" y="{ASC_Y + y * LH}">{escape(line)}</tspan>')
    a('</text>')
    for f, fr in enumerate(frames):
        kt, vals = _timeline(seq, f)
        a(f'<g opacity="{vals[0]}"><animate attributeName="opacity" calcMode="discrete" '
          f'keyTimes="{kt}" values="{vals}" dur="{PERIOD}s" repeatCount="indefinite"/><text>')
        for y, line in enumerate(fr):
            if not static[y] and line:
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


# ---------------------------------------------------------------- stack e projetos
LANG_COLORS = {
    "TypeScript": "#3178c6", "JavaScript": "#f1e05a", "Python": "#3572a5",
    "React": "#61dafb", "Tauri": "#24c8d8", "Vite": "#646cff",
    "Tailwind CSS": "#38bdf8", "Rust": "#dea584", "Kotlin": "#a97bff",
}
STACK = ["TypeScript", "JavaScript", "Python", "React", "Tauri", "Vite", "Tailwind CSS"]
PROJECTS = [
    dict(name="imprompt", desc="Refine any prompt in place with a double Ctrl+C. Desktop app, EN/PT.",
         langs=["TypeScript", "Rust"], tag="Tauri 2", url="https://github.com/0x4rthur/imprompt"),
    dict(name="textvision", desc="Real-time digital magnifier with OCR and offline TTS for low-vision users.",
         langs=["Python"], tag="OCR · TTS", url="https://github.com/0x4rthur/textvision"),
    dict(name="chordfier", desc="AI chord recognition app: point it at a song, get the chords.",
         langs=["Kotlin", "Python"], tag="coming soon", url=None),
]
SW, CARD_W, CARD_H = 1000, 320, 150


def _wrap(text, width):
    lines, cur = [], ""
    for word in text.split():
        if cur and len(cur) + 1 + len(word) > width:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    return lines + [cur] if cur else lines


def build_stack(theme):
    t = THEMES[theme]
    fs, h = 14, 32
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{SW}" height="96" viewBox="0 0 {SW} 96" '
         f'font-family="{FONT}" role="img" aria-label="Stack: {", ".join(STACK)}">',
         f'<rect x=".5" y=".5" width="{SW - 1}" height="95" rx="10" fill="{t["bg"]}" stroke="{t["border"]}"/>',
         f'<text x="24" y="32" font-size="14"><tspan fill="{t["prompt"]}">❯</tspan>'
         f'<tspan fill="{t["val"]}"> ls </tspan><tspan fill="{t["key"]}">~/stack</tspan></text>']
    widths = [30 + len(n) * fs * 0.6 + 14 for n in STACK]
    gap = (SW - 48 - sum(widths)) / (len(STACK) - 1)    # ocupa a largura toda
    x = 24
    for name, w in zip(STACK, widths):
        s.append(f'<rect x="{x}" y="48" width="{w:.1f}" height="{h}" rx="6" fill="{t["bar"]}" stroke="{t["border"]}"/>'
                 f'<circle cx="{x + 16}" cy="{48 + h / 2}" r="4.5" fill="{LANG_COLORS[name]}"/>'
                 f'<text x="{x + 28}" y="{48 + h / 2 + 4.5}" font-size="{fs}" fill="{t["val"]}">{escape(name)}</text>')
        x += w + gap
    s.append('</svg>')
    return "\n".join(s)


def build_project(theme, pr):
    t = THEMES[theme]
    W_, H_ = CARD_W, CARD_H
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W_}" height="{H_}" viewBox="0 0 {W_} {H_}" '
         f'font-family="{FONT}" role="img" aria-label="{pr["name"]}: {escape(pr["desc"])}">',
         f'<rect x=".5" y=".5" width="{W_ - 1}" height="{H_ - 1}" rx="10" fill="{t["bg"]}" stroke="{t["border"]}"/>',
         f'<path d="M.5 28V10.5a10 10 0 0 1 10-10h{W_ - 21}a10 10 0 0 1 10 10V28z" fill="{t["bar"]}"/>',
         f'<line x1="0" y1="28" x2="{W_}" y2="28" stroke="{t["border"]}"/>']
    for j, c in enumerate(("#ff5f57", "#febc2e", "#28c840")):
        s.append(f'<circle cx="{16 + j * 15}" cy="14.5" r="4.5" fill="{c}"/>')
    s.append(f'<text x="{W_ / 2}" y="18.5" text-anchor="middle" font-size="11" fill="{t["title"]}">~/projects/{pr["name"]}</text>')
    s.append(f'<text x="18" y="56" font-size="17" font-weight="700" fill="{t["key"]}">{pr["name"]}</text>')
    for i, line in enumerate(_wrap(pr["desc"], 38)[:3]):
        s.append(f'<text x="18" y="{80 + i * 17}" font-size="12.5" fill="{t["val"]}">{escape(line)}</text>')
    x = 18
    for lang in pr["langs"]:
        s.append(f'<circle cx="{x + 5}" cy="{H_ - 19}" r="5" fill="{LANG_COLORS[lang]}"/>'
                 f'<text x="{x + 15}" y="{H_ - 15}" font-size="12" fill="{t["title"]}">{lang}</text>')
        x += 15 + len(lang) * 7.2 + 14
    tw = len(pr["tag"]) * 6.6 + 16
    s.append(f'<rect x="{W_ - 18 - tw:.1f}" y="{H_ - 31}" width="{tw:.1f}" height="22" rx="11" fill="none" '
             f'stroke="{t["prompt"] if pr["url"] is None else t["border"]}"/>'
             f'<text x="{W_ - 18 - tw / 2:.1f}" y="{H_ - 16}" text-anchor="middle" font-size="11" '
             f'fill="{t["prompt"] if pr["url"] is None else t["title"]}">{escape(pr["tag"])}</text>')
    s.append('</svg>')
    return "\n".join(s)


if __name__ == "__main__":
    anim = ascii_animation()
    for th in THEMES:
        (ROOT / "assets" / f"neofetch-{th}.svg").write_text(build(th, anim), encoding="utf-8")
        (ROOT / "assets" / f"stack-{th}.svg").write_text(build_stack(th), encoding="utf-8")
        for pr in PROJECTS:
            (ROOT / "assets" / f"project-{pr['name']}-{th}.svg").write_text(build_project(th, pr), encoding="utf-8")
    print("ok", f"{len(anim[1])} frames, {sum(anim[0])} linhas fixas, ciclo de {PERIOD}s")
