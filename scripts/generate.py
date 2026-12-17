"""Gera os cards neofetch animados (dark/light) do perfil 0x4rthur.

Uso local:   python scripts/generate.py
No Actions:  roda diariamente e atualiza as estatísticas via GraphQL.
Edite INFO abaixo para trocar os textos.
"""
import json
import math
import os
import urllib.request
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
FPS = 10           # amostragem da linha do tempo da animação
PERIOD = 12        # segundos de um ciclo completo (esquerda -> direita -> esquerda)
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
# Cabeça girando: a pose "olhando à esquerda" é o avatar original e a pose
# "olhando à direita" é o espelho dele. Entre as duas, a silhueta de cada linha
# é interpolada (o contorno iluminado continua na borda) e o interior desliza
# na direção do giro; as duas fontes se fundem perto da pose frontal.
PIVOT_X, PIVOT_Y = 160, 250   # pescoço: pivô da inclinação (px do avatar)
SHIFT = 0.16                  # quanto o interior desliza durante o giro
SUB = 3                       # subamostras por célula (por eixo)


def _smooth(t):               # curva de jerk mínimo: aceleração natural
    t = min(max(t, 0.0), 1.0)
    return t * t * t * (10 - 15 * t + 6 * t * t)


def _head_weight(y):          # inclinação: cabeça inteira, pescoço parcial, ombros nada
    if y < 205:
        return 1.0
    if y > 280:
        return 0.0
    return 1.0 - (y - 205) / 75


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


def render_pose(src, yaw, roll, nod):
    """yaw: -1 = olhando à esquerda (original), +1 = olhando à direita."""
    grid, mirror, spans, mspans, w, h = src
    g = (yaw + 1) / 2                        # progresso geométrico do giro
    m = _smooth((g - 0.3) / 0.4)             # peso da fonte espelhada
    lines = []
    for cy in range(ROWS):
        row = []
        for cx in range(COLS):
            tot = 0.0
            for j in range(SUB):
                for i in range(SUB):
                    x = (cx + (i + 0.5) / SUB) / COLS * w
                    y = (cy + (j + 0.5) / SUB) / ROWS * h
                    k = _head_weight(y)
                    ang = -roll * k               # inclinação em torno do pescoço
                    dx, dy = x - PIVOT_X, y - PIVOT_Y
                    x = PIVOT_X + dx * math.cos(ang) - dy * math.sin(ang)
                    y = PIVOT_Y + dx * math.sin(ang) + dy * math.cos(ang) - nod * k
                    yi = int(y + 0.5)
                    if not 0 <= yi < h or not spans[yi]:
                        continue
                    (l0, r0), (l1, r1) = spans[yi], mspans[yi]
                    lt, rt = l0 + (l1 - l0) * g, r0 + (r1 - r0) * g
                    if rt - lt < 1:
                        continue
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


def _motion():
    """Linha do tempo (yaw, roll, nod) por amostra, em FPS, sem nenhuma pausa.

    O giro esquerda -> direita -> esquerda é uma curva contínua que só
    desacelera nas pontas; por cima dela há micro-movimentos (respiração,
    balanço, inclinação) para a cabeça nunca ficar parada. Todos os termos
    são harmônicos do período, então o loop emenda sem salto.
    """
    n = round(PERIOD * FPS)
    tau = 2 * math.pi

    def yaw_base(t):              # -1 (esquerda) .. +1 (direita), demora mais nas pontas
        c = -math.cos(tau * t / PERIOD)
        return math.copysign(abs(c) ** 0.6, c)

    out = []
    for f in range(n):
        t = f / FPS
        dt = 1 / FPS
        vel = (yaw_base(t + dt / 2) - yaw_base(t - dt / 2)) / dt      # velocidade do giro
        yaw = (yaw_base(t)
               + 0.07 * math.sin(tau * 3 * t / PERIOD + 0.6)           # balanço lento
               + 0.035 * math.sin(tau * 7 * t / PERIOD + 1.9))         # micro ajuste
        roll = (math.radians(1.8) * vel                                 # inclina para onde gira
                + math.radians(1.4) * math.sin(tau * 2 * t / PERIOD + 0.3)
                + math.radians(0.6) * math.sin(tau * 5 * t / PERIOD + 2.2))
        nod = (2.6 * abs(vel)                                           # desce um pouco ao girar
               + 2.2 * math.sin(tau * 4 * t / PERIOD)                   # respiração
               + 0.9 * math.sin(tau * 9 * t / PERIOD + 0.8))
        out.append((yaw, roll, nod))
    return out


def ascii_animation():
    """Retorna (frames únicos, sequência de índices por amostra)."""
    src = _load()
    cache, frames, seq = {}, [], []
    for yaw, roll, nod in _motion():
        key = (round(yaw, 3), round(roll, 4), round(nod, 2))
        if key not in cache:
            lines = render_pose(src, yaw, roll, nod)
            txt = "\n".join(lines)
            if txt not in cache:
                cache[txt] = len(frames)
                frames.append(lines)
            cache[key] = cache[txt]
        seq.append(cache[key])
    return frames, seq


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


def build(theme, stats, frames, seq):
    t = THEMES[theme]
    lines = info_lines(stats)
    H = round(max(ASC_Y + ROWS * LH + 24, TOP + 10 + (len(lines) + 1) * ILH + 40))
    s = []
    a = s.append
    a(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
      f'font-family="{FONT}" role="img" aria-label="{USER} — neofetch">')
    a(f'<defs><linearGradient id="g" x1="0" y1="{ASC_Y}" x2="0" y2="{ASC_Y + ROWS * LH}" gradientUnits="userSpaceOnUse">'
      f'<stop offset="0" stop-color="{t["g3"]}"/><stop offset=".55" stop-color="{t["g2"]}">'
      f'<animate attributeName="offset" values=".55;.7;.55" dur="7s" repeatCount="indefinite"/></stop>'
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
    # ASCII animado
    a(f'<g clip-path="url(#reveal)" font-size="{FS}" fill="url(#g)" xml:space="preserve">')
    total = len(seq) / FPS
    for f, fr in enumerate(frames):
        kt, vals = _timeline(seq, f)
        a(f'<g opacity="{vals[0]}"><animate attributeName="opacity" calcMode="discrete" '
          f'keyTimes="{kt}" values="{vals}" dur="{total:.2f}s" repeatCount="indefinite"/><text>')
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
    frames, seq = ascii_animation()
    for th in THEMES:
        (ROOT / "assets" / f"neofetch-{th}.svg").write_text(build(th, stats, frames, seq), encoding="utf-8")
    print("ok", stats, f"{len(frames)} frames, {len(seq) / FPS:.1f}s")
