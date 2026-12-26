"""Generate the repo's SVG visuals: banner, architecture, heal loop.

Run from the repo root:  python docs/images/generate.py docs/images
No dependencies beyond the Python standard library.
"""
import math
import sys
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)

FONT = "'Segoe UI', 'Inter', 'Helvetica Neue', Arial, sans-serif"
MONO = "'Cascadia Code', 'Consolas', 'SFMono-Regular', Menlo, monospace"
BG1, BG2 = "#0A1020", "#0F1B33"
PANEL, PANEL2, BORDER = "#111C33", "#0D1629", "#24375A"
TEXT, MUTED, DIM = "#E8EEF8", "#9AAECB", "#6B7F9E"
ORANGE, TEAL, GREEN, RED, PURPLE, BLUE, YELLOW = "#FF9900", "#2DD4BF", "#34D399", "#F87171", "#A78BFA", "#60A5FA", "#FBBF24"


def tw(text, size, bold=False):
    """Rough text width for layout."""
    return len(text) * size * (0.60 if bold else 0.55)


def t(x, y, s, size=14, fill=TEXT, weight=400, anchor="start", family=FONT, extra=""):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" '
            f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" {extra}>{escape(s)}</text>')


def rect(x, y, w, h, fill=PANEL, stroke=BORDER, r=14, sw=1.5, extra=""):
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}" {extra}/>')


def chip(x, y, label, color, size=13, pad=12, h=28, fill_op=0.12):
    w = tw(label, size, True) + pad * 2
    return (rect(x, y, w, h, fill=color, stroke=color, r=h / 2, sw=1,
                 extra=f'fill-opacity="{fill_op}" stroke-opacity="0.55"')
            + t(x + w / 2, y + h / 2 + size * 0.36, label, size, color, 600, "middle")), w


def defs(extra=""):
    return f'''<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{BG1}"/><stop offset="1" stop-color="{BG2}"/>
  </linearGradient>
  <pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">
    <path d="M32 0H0V32" fill="none" stroke="#1B2A47" stroke-width="0.6" stroke-opacity="0.55"/>
  </pattern>
  <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
    <feGaussianBlur stdDeviation="6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
  <filter id="shadow" x="-20%" y="-20%" width="140%" height="140%">
    <feDropShadow dx="0" dy="6" stdDeviation="10" flood-color="#000" flood-opacity="0.35"/>
  </filter>
  <marker id="arTeal" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{TEAL}"/></marker>
  <marker id="arOrange" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{ORANGE}"/></marker>
  <marker id="arPurple" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{PURPLE}"/></marker>
  <marker id="arMuted" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{MUTED}"/></marker>
  <marker id="arRed" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{RED}"/></marker>
  {extra}
</defs>'''


def svg(w, h, body, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(title)}">\n'
            f'<title>{escape(title)}</title>\n{body}\n</svg>\n')


def shield(cx, cy, s, color=TEAL):
    """A shield with a check mark, size s = half width."""
    p = (f"M{cx},{cy - s * 1.15} L{cx + s},{cy - s * 0.75} L{cx + s},{cy + s * 0.05} "
         f"Q{cx + s},{cy + s * 0.85} {cx},{cy + s * 1.25} Q{cx - s},{cy + s * 0.85} {cx - s},{cy + s * 0.05} "
         f"L{cx - s},{cy - s * 0.75} Z")
    chk = f"M{cx - s * 0.42},{cy + s * 0.02} L{cx - s * 0.1},{cy + s * 0.36} L{cx + s * 0.48},{cy - s * 0.3}"
    return (f'<path d="{p}" fill="{color}" fill-opacity="0.12" stroke="{color}" stroke-width="{max(2, s / 12):.1f}" stroke-linejoin="round" filter="url(#glow)"/>'
            f'<path d="{chk}" fill="none" stroke="{color}" stroke-width="{max(3, s / 7):.1f}" stroke-linecap="round" stroke-linejoin="round"/>')


def heptagon(cx, cy, r, color=BLUE, sw=2.5, op=0.15):
    pts = " ".join(f"{cx + r * math.sin(2 * math.pi * i / 7):.1f},{cy - r * math.cos(2 * math.pi * i / 7):.1f}" for i in range(7))
    return f'<polygon points="{pts}" fill="{color}" fill-opacity="{op}" stroke="{color}" stroke-width="{sw}" stroke-linejoin="round"/>'


def spark(cx, cy, r, color=PURPLE):
    """A four-point AI spark."""
    k = r * 0.28
    d = (f"M{cx},{cy - r} Q{cx + k},{cy - k} {cx + r},{cy} Q{cx + k},{cy + k} {cx},{cy + r} "
         f"Q{cx - k},{cy + k} {cx - r},{cy} Q{cx - k},{cy - k} {cx},{cy - r} Z")
    return f'<path d="{d}" fill="{color}" filter="url(#glow)"/>'


# ─── 1. Banner ───────────────────────────────────────────────────────────────
# Sized so the smallest text is still readable when GitHub shrinks the image
# to the README width (about 880 px).

def banner():
    W, H = 1280, 470
    b = [defs(f'''<linearGradient id="pulse" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{GREEN}"/><stop offset="0.62" stop-color="{GREEN}"/>
    <stop offset="0.72" stop-color="{RED}"/><stop offset="1" stop-color="{RED}"/></linearGradient>'''),
         f'<rect width="{W}" height="{H}" fill="url(#bg)"/>', f'<rect width="{W}" height="{H}" fill="url(#grid)"/>',
         f'<circle cx="1030" cy="250" r="230" fill="{TEAL}" fill-opacity="0.05"/>']
    b.append(spark(62, 62, 12))
    b.append(t(86, 69, "POWERED BY AMAZON NOVA PRO LLM ON AMAZON BEDROCK", 19, PURPLE, 800, extra='letter-spacing="1.2"'))
    b.append(t(50, 150, "Self-Healing Agent", 70, TEXT, 800))
    b.append(t(50, 225, "for Amazon EKS", 70, ORANGE, 800))
    b.append(t(50, 285, "The LLM suggests.", 34, TEXT, 800))
    b.append(t(380, 285, "The code decides.", 34, YELLOW, 800))
    b.append(t(50, 328, "Every fix passes guardrails and is verified. No access keys.", 22, MUTED, 500))
    x = 50
    for label, col in [("Amazon EKS", ORANGE), ("Nova Pro LLM", PURPLE), ("Amazon Bedrock", PURPLE), ("Guardrails", YELLOW), ("IRSA + OIDC", BLUE)]:
        c, w = chip(x, 370, label, col, 19, pad=14, h=40)
        b.append(c)
        x += w + 12
    # heartbeat: healthy -> failure -> shield -> healed
    y0 = 270
    pts = [(780, y0), (812, y0), (824, y0 - 26), (836, y0 + 22), (848, y0), (868, y0),
           (878, y0 - 64), (890, y0 + 74), (902, y0 - 40), (912, y0 + 24), (920, y0), (936, y0)]
    path = "M" + " L".join(f"{a},{c}" for a, c in pts)
    b.append(f'<path d="{path}" fill="none" stroke="url(#pulse)" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" filter="url(#glow)"/>')
    b.append(f'<path d="M1124,{y0} L1250,{y0}" fill="none" stroke="{TEAL}" stroke-width="5" stroke-linecap="round" filter="url(#glow)"/>')
    b.append(heptagon(1030, y0, 92, BLUE, 3, 0.10))
    b.append(shield(1030, y0 - 4, 52, TEAL))
    b.append(f'<circle cx="884" cy="{y0 - 64}" r="8" fill="{RED}" filter="url(#glow)"/>')
    b.append(t(884, y0 - 84, "ErrImagePull", 18, RED, 700, "middle", MONO))
    # Nova Pro callout
    b.append(rect(800, 34, 452, 104, PURPLE, PURPLE, 16, 2, 'fill-opacity="0.15" stroke-opacity="0.85" filter="url(#glow)"'))
    b.append(spark(830, 70, 14))
    b.append(t(854, 78, "Nova Pro LLM diagnosis", 23, PURPLE, 800))
    b.append(t(826, 118, '"image tag does not exist"', 18, TEXT, 600, family=MONO))
    b.append(t(1232, 118, "→ ROLLBACK", 18, ORANGE, 800, "end", family=MONO))
    b.append(t(1030, y0 + 132, "HEALED in 6.1 s", 26, GREEN, 800, "middle", MONO))
    return svg(W, H, "\n".join(b), "Self-Healing Agent for Amazon EKS, powered by the Amazon Nova Pro LLM on Amazon Bedrock. The LLM suggests, the code decides.")


# ─── 2. Architecture ─────────────────────────────────────────────────────────

def box_title(x, y, title, sub, color, size=26, sub_size=19):
    return (f'<circle cx="{x + 10}" cy="{y - 8}" r="7" fill="{color}"/>'
            + t(x + 28, y, title, size, TEXT, 800) + (t(x + 28, y + 30, sub, sub_size, MUTED, 500) if sub else ""))


def architecture():
    W, H = 1520, 1140
    b = [defs(), f'<rect width="{W}" height="{H}" fill="url(#bg)"/>', f'<rect width="{W}" height="{H}" fill="url(#grid)"/>']
    b.append(t(40, 64, "Architecture", 44, TEXT, 800))
    b.append(t(40, 104, "The Nova Pro LLM diagnoses. Guardrails decide. No access keys anywhere.", 24, MUTED, 500))

    # left column
    b.append(rect(40, 160, 310, 220, PANEL, BORDER, 18, 2, 'filter="url(#shadow)"'))
    b.append(box_title(58, 204, "GitHub Actions", "on every push", BLUE, sub_size=21))
    b.append(t(70, 278, "tests → build → push", 22, TEXT, 600))
    c, _ = chip(70, 304, "OIDC, no keys", BLUE, 19, pad=14, h=40)
    b.append(c)
    b.append(f'<path d="M195,382 L195,476" stroke="{BLUE}" stroke-width="3" fill="none" marker-end="url(#arTeal)"/>')
    b.append(t(212, 436, "push", 20, MUTED, 600))
    b.append(rect(40, 480, 310, 150, PANEL, BORDER, 18, 2, 'filter="url(#shadow)"'))
    b.append(box_title(58, 524, "Amazon ECR", "agent image", ORANGE, sub_size=21))
    b.append(t(70, 600, ":sha  :latest", 20, TEXT, 600, family=MONO))
    b.append(f'<path d="M350,560 C380,560 380,440 408,440" stroke="{ORANGE}" stroke-width="3" fill="none" stroke-dasharray="7 6" marker-end="url(#arOrange)"/>')
    b.append(t(356, 602, "pull", 20, ORANGE, 700))

    # EKS cluster
    b.append(rect(400, 140, 700, 800, "#0C1528", ORANGE, 24, 2.5, 'stroke-dasharray="10 7" stroke-opacity="0.85"'))
    b.append(heptagon(436, 180, 17, ORANGE, 2.5, 0.2))
    b.append(t(466, 190, "Amazon EKS", 28, ORANGE, 800))

    # agent namespace
    b.append(rect(420, 220, 660, 300, PANEL2, BORDER, 18, 1.5))
    b.append(t(440, 254, "namespace: self-healing-system", 20, DIM, 600, family=MONO))
    b.append(rect(436, 272, 628, 232, PANEL, TEAL, 16, 2.5, 'filter="url(#shadow)"'))
    b.append(shield(476, 316, 20, TEAL))
    b.append(t(510, 324, "self-healing-agent", 28, TEXT, 800))
    b.append(t(510, 358, "Python · 1 replica · IRSA role", 21, MUTED, 500))
    steps = [("Detect", TEAL), ("Evidence", TEAL), ("Nova LLM", PURPLE), ("Guardrails", YELLOW), ("Act", ORANGE), ("Verify", GREEN)]
    widths = [tw(s, 18, True) + 14 for s, _ in steps]
    gap = (596 - sum(widths)) / (len(steps) - 1)
    x = 452
    for (s, col), cw in zip(steps, widths):
        b.append(rect(x, 390, cw, 52, col, col, 12, 1.5, 'fill-opacity="0.15" stroke-opacity="0.7"'))
        b.append(t(x + cw / 2, 423, s, 18, col, 800, "middle"))
        x += cw + gap
    b.append(t(452, 482, "namespaced Role · non-root · read-only", 21, MUTED, 500))

    # arrows between namespaces
    b.append(f'<path d="M560,520 L560,616" stroke="{TEAL}" stroke-width="3" fill="none" marker-end="url(#arTeal)"/>')
    b.append(t(576, 576, "watch + read logs", 20, TEAL, 700))
    b.append(f'<path d="M820,520 L820,616" stroke="{ORANGE}" stroke-width="3" fill="none" marker-end="url(#arOrange)"/>')
    b.append(t(836, 576, "fix, if allowed", 20, ORANGE, 700))

    # demo namespace
    b.append(rect(420, 600, 660, 320, PANEL2, BORDER, 18, 1.5))
    b.append(t(440, 634, "namespace: demo", 20, DIM, 600, family=MONO))
    b.append(rect(436, 652, 380, 250, PANEL, BORDER, 16, 2, 'filter="url(#shadow)"'))
    b.append(t(458, 694, "demo-web (nginx)", 24, TEXT, 800))
    b.append(t(458, 726, "opt-in label set", 21, MUTED, 500))
    b.append(heptagon(520, 800, 40, RED, 2.5, 0.12))
    b.append(f'<path d="M506,786 L534,814 M534,786 L506,814" stroke="{RED}" stroke-width="4.5" stroke-linecap="round"/>')
    b.append(t(520, 874, "bad release", 18, RED, 700, "middle"))
    b.append(f'<path d="M570,800 L680,800" stroke="{TEAL}" stroke-width="3" stroke-dasharray="7 6" marker-end="url(#arTeal)"/>')
    b.append(t(625, 786, "rollback", 17, TEAL, 800, "middle"))
    b.append(heptagon(734, 800, 40, GREEN, 2.5, 0.12))
    b.append(f'<path d="M716,801 L729,814 L753,787" stroke="{GREEN}" stroke-width="4.5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>')
    b.append(t(734, 874, "known-good", 18, GREEN, 700, "middle"))

    b.append(rect(832, 652, 232, 118, PANEL, BORDER, 16, 2))
    b.append(t(852, 692, "Uptime ticker", 21, TEXT, 800))
    b.append(t(852, 724, "200 000", 20, RED, 700, family=MONO))
    b.append(t(852, 752, "200 200", 20, GREEN, 700, family=MONO))
    b.append(rect(832, 784, 232, 118, PANEL, BORDER, 16, 2))
    b.append(t(852, 824, "K8s Events", 21, TEXT, 800))
    b.append(t(852, 856, "audit trail +", 21, MUTED, 500))
    b.append(t(852, 884, "Prometheus", 21, MUTED, 500))

    # right column: Nova Pro, STS, least privilege
    b.append(rect(1150, 160, 330, 270, "#1A1636", PURPLE, 18, 3, 'filter="url(#glow)"'))
    b.append(spark(1180, 200, 15))
    b.append(t(1206, 210, "Amazon Nova Pro", 27, PURPLE, 800))
    b.append(t(1176, 248, "the LLM on Amazon Bedrock", 20, TEXT, 600))
    for i, s in enumerate(["Converse API, temp 0", "in: events + logs", "out: root cause +", "one action (JSON)"]):
        b.append(t(1176, 296 + i * 31, s, 21, MUTED, 500))
    b.append(f'<path d="M1066,330 L1146,300" stroke="{PURPLE}" stroke-width="3.5" fill="none" marker-start="url(#arPurple)" marker-end="url(#arPurple)"/>')

    b.append(rect(1150, 480, 330, 150, PANEL, BLUE, 18, 2.5))
    b.append(box_title(1170, 526, "AWS STS", "IRSA: short-lived", BLUE, sub_size=21))
    b.append(t(1198, 590, "credentials, no keys", 21, MUTED, 500))
    b.append(f'<path d="M1066,470 C1110,470 1110,560 1146,560" stroke="{BLUE}" stroke-width="3" fill="none" marker-end="url(#arTeal)"/>')

    b.append(rect(1150, 680, 330, 200, PANEL, BORDER, 18, 2))
    b.append(box_title(1170, 736, "Least privilege", "", GREEN))
    for i, s in enumerate(["IAM: one model only", "K8s: one namespace", "no access to Secrets"]):
        b.append(t(1198, 784 + i * 36, s, 22, MUTED, 500))

    # guardrails, two rows
    b.append(t(40, 1000, "Guardrails: the LLM suggests, the code decides", 28, YELLOW, 800))
    rows = [["Allowed actions per failure", "Known-good rollback only", "Logs untrusted + redacted", "Confidence gate"],
            ["Circuit breaker 3/hour", "Memory cap 512Mi", "Opt-in label", "Dry-run mode"]]
    for r, row in enumerate(rows):
        x = 40
        for g in row:
            c, w = chip(x, 1022 + r * 54, g, YELLOW, 20, pad=14, h=44, fill_op=0.09)
            b.append(c)
            x += w + 12
    return svg(W, H, "\n".join(b), "Architecture: the agent in Amazon EKS asks the Amazon Nova Pro LLM on Amazon Bedrock and acts only when the guardrails allow it")


# ─── 3. Heal loop ────────────────────────────────────────────────────────────

def loop():
    W, H = 1240, 820
    cx, cy, rx, ry = 620, 450, 420, 250
    b = [defs(), f'<rect width="{W}" height="{H}" fill="url(#bg)"/>', f'<rect width="{W}" height="{H}" fill="url(#grid)"/>']
    b.append(t(40, 62, "The self-healing loop", 42, TEXT, 800))
    b.append(t(40, 100, "Every 15 seconds. The LLM diagnoses, the code decides, the result is verified.", 22, MUTED, 500))
    b.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="none" stroke="{TEAL}" stroke-width="3" stroke-dasharray="3 10" stroke-linecap="round" stroke-opacity="0.8"/>')
    for deg in (-60, 0, 60, 120, 180, 240):
        th = math.radians(deg)
        px, py = cx + rx * math.cos(th), cy + ry * math.sin(th)
        ang = math.degrees(math.atan2(ry * math.cos(th), -rx * math.sin(th)))
        b.append(f'<path d="M-11,-10 L11,0 L-11,10 z" fill="{TEAL}" transform="translate({px:.1f},{py:.1f}) rotate({ang:.1f})"/>')
    nodes = [
        (-90, "1 Detect", ["crash · OOM · bad image", "config errors"], TEAL),
        (-30, "2 Collect evidence", ["events + logs (redacted)", "known-good revisions"], TEAL),
        (30, "3 Ask Nova Pro LLM", ["on Amazon Bedrock", "root cause + one action"], PURPLE),
        (90, "4 Guardrails check", ["allowed? known-good?", "confident? budget left?"], YELLOW),
        (150, "5 Act", ["rollback · restart", "+memory · or alert"], ORANGE),
        (210, "6 Verify + record", ["newest revision ready", "Event + metrics"], GREEN),
    ]
    bw, bh = 320, 124
    for deg, title, lines, col in nodes:
        th = math.radians(deg)
        nx, ny = cx + rx * math.cos(th), cy + ry * math.sin(th)
        x, y = nx - bw / 2, ny - bh / 2
        llm = col == PURPLE
        b.append(rect(x, y, bw, bh, "#1A1636" if llm else PANEL, col, 18, 3 if llm else 2.5,
                      'filter="url(#glow)"' if llm else 'filter="url(#shadow)"'))
        b.append(f'<rect x="{x:.1f}" y="{y + 20:.1f}" width="5" height="{bh - 40}" rx="2.5" fill="{col}"/>')
        b.append(t(x + 24, y + 40, title, 24, col, 800))
        if llm:
            b.append(spark(x + bw - 28, y + 32, 13))
        for i, l in enumerate(lines):
            b.append(t(x + 24, y + 74 + i * 28, l, 19, MUTED, 500))
    b.append(shield(cx, cy - 58, 46, YELLOW))
    b.append(t(cx, cy + 36, "THE LLM SUGGESTS.", 28, TEXT, 800, "middle", extra='letter-spacing="1"'))
    b.append(t(cx, cy + 74, "THE CODE DECIDES.", 28, YELLOW, 800, "middle", extra='letter-spacing="1"'))
    # blocked branch from node 4
    by = cy + ry
    b.append(f'<path d="M{cx + 160},{by + 10} C{cx + 200},{by + 10} {cx + 205},{by + 52} {cx + 236},{by + 52}" stroke="{RED}" stroke-width="3" fill="none" stroke-dasharray="7 6" marker-end="url(#arRed)"/>')
    b.append(rect(cx + 240, by + 28, 350, 50, RED, RED, 25, 1.5, 'fill-opacity="0.12" stroke-opacity="0.7"'))
    b.append(t(cx + 415, by + 60, "blocked → alert a human", 20, RED, 800, "middle"))
    return svg(W, H, "\n".join(b), "The self-healing loop: detect, collect evidence, ask the Nova Pro LLM, guardrails check, act, verify")


if __name__ == "__main__":
    for name, fn in [("banner.svg", banner), ("architecture.svg", architecture), ("heal-loop.svg", loop)]:
        (OUT / name).write_text(fn(), encoding="utf-8")
        print("wrote", OUT / name)
