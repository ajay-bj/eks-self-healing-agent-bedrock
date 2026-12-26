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

def banner():
    W, H = 1280, 400
    b = [defs(f'''<linearGradient id="pulse" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{GREEN}"/><stop offset="0.62" stop-color="{GREEN}"/>
    <stop offset="0.72" stop-color="{RED}"/><stop offset="1" stop-color="{RED}"/></linearGradient>'''),
         f'<rect width="{W}" height="{H}" fill="url(#bg)"/>', f'<rect width="{W}" height="{H}" fill="url(#grid)"/>',
         f'<circle cx="1010" cy="200" r="230" fill="{TEAL}" fill-opacity="0.05"/>',
         f'<circle cx="1010" cy="200" r="150" fill="{TEAL}" fill-opacity="0.05"/>']
    # text
    b.append(spark(73, 79, 9))
    b.append(t(92, 84, "POWERED BY THE AMAZON NOVA PRO LLM ON AMAZON BEDROCK", 14, PURPLE, 800, extra='letter-spacing="2"'))
    b.append(t(64, 150, "Self-Healing Agent", 58, TEXT, 800))
    b.append(t(64, 214, "for Amazon EKS", 58, ORANGE, 800))
    b.append(t(64, 258, "Amazon Nova Pro diagnoses the failure. Guardrails decide the fix.", 20, MUTED, 500))
    b.append(t(64, 284, "Every heal is verified. No access keys anywhere.", 20, MUTED, 500))
    x = 64
    for label, col in [("Amazon EKS", ORANGE), ("Amazon Nova Pro LLM", PURPLE), ("Amazon Bedrock", PURPLE),
                       ("IRSA", BLUE), ("GitHub Actions OIDC", BLUE), ("Python", GREEN)]:
        c, w = chip(x, 316, label, col)
        b.append(c)
        x += w + 10
    # heartbeat: healthy -> failure -> healed
    y0 = 200
    pts = [(700, y0), (760, y0), (775, y0 - 30), (790, y0 + 26), (805, y0), (850, y0),
           (862, y0 - 70), (876, y0 + 84), (890, y0 - 46), (902, y0 + 30), (914, y0), (950, y0)]
    path = "M" + " L".join(f"{a},{c}" for a, c in pts)
    b.append(f'<path d="{path} L916,{y0}" fill="none" stroke="url(#pulse)" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" filter="url(#glow)"/>')
    b.append(f'<path d="M1104,{y0} L1230,{y0}" fill="none" stroke="{TEAL}" stroke-width="4" stroke-linecap="round" filter="url(#glow)"/>')
    b.append(heptagon(1010, y0, 92, BLUE, 2.5, 0.10))
    b.append(shield(1010, y0 - 4, 52, TEAL))
    b.append(f'<circle cx="868" cy="{y0 - 70}" r="7" fill="{RED}" filter="url(#glow)"/>')
    b.append(t(868, y0 - 88, "ErrImagePull", 13, RED, 700, "middle", MONO))
    # Nova Pro callout: the LLM explains the spike
    b.append(rect(906, 22, 360, 62, PURPLE, PURPLE, 14, 1.6, 'fill-opacity="0.14" stroke-opacity="0.8" filter="url(#glow)"'))
    b.append(spark(932, 53, 12))
    b.append(t(954, 48, "Amazon Nova Pro · LLM diagnosis", 15, PURPLE, 800))
    b.append(t(954, 70, "\"image tag does not exist\" → ROLLBACK", 12, TEXT, 500, family=MONO))
    b.append(f'<path d="M906,62 C900,66 885,90 872,118" stroke="{PURPLE}" stroke-width="2" fill="none" stroke-dasharray="4 4"/>')
    b.append(t(1010, y0 + 128, "HEALED in 6.1 s", 16, GREEN, 700, "middle", MONO))
    b.append(t(1010, y0 + 150, "rolled back to a known-good revision", 13, DIM, 500, "middle", MONO))
    return svg(W, H, "\n".join(b), "Self-Healing Agent for Amazon EKS, powered by Amazon Bedrock Nova Pro")


# ─── 2. Architecture ─────────────────────────────────────────────────────────

def box_title(x, y, title, sub, color):
    return (f'<circle cx="{x + 10}" cy="{y - 5}" r="5" fill="{color}"/>'
            + t(x + 24, y, title, 18, TEXT, 700) + (t(x + 24, y + 22, sub, 13, MUTED, 500) if sub else ""))


def architecture():
    W, H = 1480, 940
    b = [defs(), f'<rect width="{W}" height="{H}" fill="url(#bg)"/>', f'<rect width="{W}" height="{H}" fill="url(#grid)"/>']
    b.append(t(48, 56, "Architecture", 30, TEXT, 800))
    b.append(t(48, 84, "The agent runs inside the cluster, asks the Amazon Nova Pro LLM for a diagnosis, and only acts when the guardrails allow it.", 15, MUTED, 500))

    # left column: GitHub Actions + ECR
    b.append(rect(48, 140, 270, 200, filter_ := PANEL, BORDER, extra='filter="url(#shadow)"'))
    b.append(box_title(64, 176, "GitHub Actions", "on push to master", BLUE))
    for i, s in enumerate(["1  pytest (22 tests)", "2  docker build", "3  push :sha and :latest"]):
        b.append(t(84, 228 + i * 26, s, 14, TEXT, 500, family=MONO))
    c, _ = chip(84, 300, "OIDC · no stored keys", BLUE, 12, h=26)
    b.append(c)

    b.append(rect(48, 430, 270, 130, PANEL, BORDER, extra='filter="url(#shadow)"'))
    b.append(box_title(64, 466, "Amazon ECR", "private image registry", ORANGE))
    b.append(t(84, 520, "self-healing-agent", 14, TEXT, 600, family=MONO))
    b.append(t(84, 542, ":<commit-sha>  :latest", 13, MUTED, 500, family=MONO))
    b.append(f'<path d="M183,342 L183,426" stroke="{BLUE}" stroke-width="2.5" fill="none" marker-end="url(#arTeal)"/>')
    b.append(t(196, 390, "push image", 13, MUTED, 600))

    # EKS cluster
    b.append(rect(370, 120, 700, 700, "#0C1528", ORANGE, 22, 2, 'stroke-dasharray="8 6" stroke-opacity="0.8"'))
    b.append(heptagon(400, 152, 13, ORANGE, 2, 0.2))
    b.append(t(424, 158, "Amazon EKS", 18, ORANGE, 800))
    b.append(t(540, 158, "cluster self-healing-demo · 1 × t3.medium · Kubernetes 1.37", 13, MUTED, 500))

    # ns self-healing-system
    b.append(rect(395, 185, 650, 270, PANEL2, BORDER, 16))
    b.append(t(415, 212, "namespace: self-healing-system", 13, DIM, 600, family=MONO))
    b.append(rect(415, 228, 610, 205, PANEL, TEAL, 14, 2, 'filter="url(#shadow)"'))
    b.append(shield(448, 262, 15, TEAL))
    b.append(t(474, 262, "self-healing-agent", 19, TEXT, 800))
    b.append(t(474, 284, "Python · ~1k lines · 1 replica (Recreate)", 13, MUTED, 500))
    steps = [("Detect", TEAL), ("Evidence", TEAL), ("Nova LLM", PURPLE), ("Guardrails", YELLOW), ("Act", ORANGE), ("Verify", GREEN)]
    x = 435
    cw, gap = 84, 14
    for i, (s, col) in enumerate(steps):
        b.append(rect(x, 308, cw, 38, col, col, 10, 1.2, 'fill-opacity="0.13" stroke-opacity="0.6"'))
        b.append(t(x + cw / 2, 332, s, 13, col, 700, "middle"))
        if i < len(steps) - 1:
            b.append(f'<path d="M{x + cw + 2},327 L{x + cw + gap - 2},327" stroke="{MUTED}" stroke-width="1.5" marker-end="url(#arMuted)"/>')
        x += cw + gap
    b.append(t(435, 378, "ServiceAccount → IAM role via IRSA (no keys)   ·   namespaced Role only", 13, MUTED, 500))
    b.append(t(435, 400, "non-root · read-only filesystem · all capabilities dropped", 13, MUTED, 500))
    b.append(t(435, 422, "/healthz  /metrics  :8000", 13, DIM, 500, family=MONO))

    # arrows to demo namespace
    b.append(f'<path d="M560,435 L560,548" stroke="{TEAL}" stroke-width="2.5" fill="none" marker-end="url(#arTeal)"/>')
    b.append(t(574, 486, "watch pods", 13, TEAL, 600))
    b.append(t(574, 504, "read events + logs", 13, MUTED, 500))
    b.append(f'<path d="M800,435 L800,548" stroke="{ORANGE}" stroke-width="2.5" fill="none" marker-end="url(#arOrange)"/>')
    b.append(t(814, 486, "rollback · restart · +memory", 13, ORANGE, 600))
    b.append(t(814, 504, "only if the guardrails allow", 13, MUTED, 500))

    # ns demo
    b.append(rect(395, 530, 650, 270, PANEL2, BORDER, 16))
    b.append(t(415, 557, "namespace: demo", 13, DIM, 600, family=MONO))
    b.append(rect(415, 572, 370, 208, PANEL, BORDER, 14, 1.5, 'filter="url(#shadow)"'))
    b.append(t(435, 604, "Deployment demo-web", 17, TEXT, 700))
    b.append(t(435, 625, "nginx · label self-healing/enabled=true", 13, MUTED, 500, family=MONO))
    # pods: failing rev -> healthy rev
    b.append(heptagon(480, 690, 34, RED, 2.2, 0.12))
    b.append(f'<path d="M468,678 L492,702 M492,678 L468,702" stroke="{RED}" stroke-width="3.5" stroke-linecap="round"/>')
    b.append(t(480, 748, "rev 2: bad image", 12, RED, 600, "middle", MONO))
    b.append(f'<path d="M528,690 L640,690" stroke="{TEAL}" stroke-width="2.5" stroke-dasharray="6 5" marker-end="url(#arTeal)"/>')
    b.append(t(584, 678, "rollback", 12, TEAL, 700, "middle"))
    b.append(heptagon(690, 690, 34, GREEN, 2.2, 0.12))
    b.append(f'<path d="M675,691 L686,702 L706,679" stroke="{GREEN}" stroke-width="3.5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>')
    b.append(t(690, 748, "rev 1: known-good", 12, GREEN, 600, "middle", MONO))

    b.append(rect(805, 572, 220, 96, PANEL, BORDER, 14))
    b.append(t(825, 602, "Uptime ticker", 15, TEXT, 700))
    b.append(t(825, 630, "200 200 000 000", 13, RED, 600, family=MONO))
    b.append(t(825, 652, "200 200 200 200", 13, GREEN, 600, family=MONO))
    b.append(rect(805, 684, 220, 96, PANEL, BORDER, 14))
    b.append(t(825, 714, "Kubernetes Events", 15, TEXT, 700))
    b.append(t(825, 738, "audit trail of every", 13, MUTED, 500))
    b.append(t(825, 758, "decision + Prometheus", 13, MUTED, 500))

    # ECR -> agent (pull)
    b.append(f'<path d="M318,495 C360,495 372,380 413,380" stroke="{ORANGE}" stroke-width="2.2" fill="none" stroke-dasharray="6 5" marker-end="url(#arOrange)"/>')
    b.append(t(326, 412, "pull", 13, ORANGE, 600))

    # right column: Bedrock, STS, IAM
    b.append(rect(1160, 185, 272, 190, "#1A1636", PURPLE, 16, 2.5, 'filter="url(#glow)"'))
    b.append(spark(1186, 216, 11))
    b.append(t(1206, 223, "Amazon Nova Pro", 20, PURPLE, 800))
    b.append(t(1206, 245, "the LLM · on Amazon Bedrock", 13, MUTED, 600))

    for i, s in enumerate(["Converse API · temperature 0", "evidence in, JSON out:", "root cause · action ·", "revision · confidence"]):
        b.append(t(1200, 278 + i * 22, s, 13, TEXT if i == 0 else MUTED, 600 if i == 0 else 500))
    b.append(f'<path d="M1027,300 L1156,282" stroke="{PURPLE}" stroke-width="2.5" fill="none" marker-start="url(#arPurple)" marker-end="url(#arPurple)"/>')
    b.append(t(1115, 250, "LLM", 13, PURPLE, 800, "middle") + t(1115, 268, "diagnosis", 13, PURPLE, 700, "middle"))

    b.append(rect(1160, 420, 272, 140, PANEL, BLUE, 16, 1.8))
    b.append(box_title(1176, 456, "AWS STS", "short-lived credentials", BLUE))
    b.append(t(1200, 508, "AssumeRoleWithWebIdentity", 13, TEXT, 600, family=MONO))
    b.append(t(1200, 530, "via the cluster's OIDC provider", 13, MUTED, 500))
    b.append(f'<path d="M1027,410 C1100,410 1110,480 1156,480" stroke="{BLUE}" stroke-width="2.2" fill="none" marker-end="url(#arTeal)"/>')
    b.append(t(1098, 470, "IRSA", 13, BLUE, 700))

    b.append(rect(1160, 600, 272, 200, PANEL, BORDER, 16))
    b.append(box_title(1176, 636, "Least privilege", "", GREEN))
    for i, s in enumerate(["IAM: bedrock:InvokeModel", "on ONE model, nothing else", "", "Kubernetes: a Role in demo", "(not a ClusterRole), no", "access to Secrets"]):
        b.append(t(1200, 672 + i * 21, s, 13, MUTED if s else MUTED, 500))

    # guardrails strip
    b.append(t(48, 868, "Guardrails in src/guardrails.py · the model suggests, the code decides", 15, YELLOW, 700))
    x = 48
    for g in ["Action allowlist per failure", "Known-good rollback only", "Logs untrusted + redacted", "Confidence gate",
              "Circuit breaker 3/h", "Memory cap 512Mi", "Opt-in label", "Dry-run mode"]:
        c, w = chip(x, 884, g, YELLOW, 12, pad=10, h=28, fill_op=0.08)
        b.append(c)
        x += w + 8
    return svg(W, H, "\n".join(b), "Architecture of the self-healing agent on Amazon EKS with Amazon Bedrock")


# ─── 3. Heal loop ────────────────────────────────────────────────────────────

def loop():
    W, H = 1240, 720
    cx, cy, rx, ry = 620, 380, 430, 225
    b = [defs(), f'<rect width="{W}" height="{H}" fill="url(#bg)"/>', f'<rect width="{W}" height="{H}" fill="url(#grid)"/>']
    b.append(t(48, 56, "The self-healing loop", 30, TEXT, 800))
    b.append(t(48, 84, "Runs every 15 seconds. The Amazon Nova Pro LLM diagnoses; every fix passes the guardrails and is verified before it counts.", 15, MUTED, 500))
    b.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="none" stroke="{TEAL}" stroke-width="2.5" stroke-dasharray="3 9" stroke-linecap="round" stroke-opacity="0.8"/>')
    # arrowheads at midpoints (clockwise)
    for deg in (-60, 0, 60, 120, 180, 240):
        th = math.radians(deg)
        px, py = cx + rx * math.cos(th), cy + ry * math.sin(th)
        ang = math.degrees(math.atan2(ry * math.cos(th), -rx * math.sin(th)))
        b.append(f'<path d="M-9,-8 L9,0 L-9,8 z" fill="{TEAL}" transform="translate({px:.1f},{py:.1f}) rotate({ang:.1f})"/>')
    nodes = [
        (-90, "1  Detect", ["CrashLoopBackOff · OOMKilled", "ImagePullBackOff · config errors"], TEAL),
        (-30, "2  Collect evidence", ["events · logs (secrets redacted)", "known-good revisions"], TEAL),
        (30, "3  Ask the Nova Pro LLM", ["Amazon Bedrock · Converse API", "root cause + one action (JSON)"], PURPLE),
        (90, "4  Guardrails check", ["allowed action? known-good rev?", "confident? budget left?"], YELLOW),
        (150, "5  Act", ["rollback · restart pod", "+memory · or alert only"], ORANGE),
        (210, "6  Verify and record", ["newest revision fully ready", "Kubernetes Event + metrics"], GREEN),
    ]
    bw, bh = 280, 100
    for deg, title, lines, col in nodes:
        th = math.radians(deg)
        nx, ny = cx + rx * math.cos(th), cy + ry * math.sin(th)
        x, y = nx - bw / 2, ny - bh / 2
        llm = col == PURPLE
        b.append(rect(x, y, bw, bh, "#1A1636" if llm else PANEL, col, 16, 2.5 if llm else 2,
                      'filter="url(#glow)"' if llm else 'filter="url(#shadow)"'))
        if llm:
            b.append(spark(x + bw - 24, y + 26, 10))
        b.append(f'<rect x="{x:.1f}" y="{y + 18:.1f}" width="4" height="{bh - 36}" rx="2" fill="{col}"/>')
        b.append(t(x + 22, y + 34, title, 18, col, 800))
        for i, l in enumerate(lines):
            b.append(t(x + 22, y + 60 + i * 21, l, 13.5, MUTED, 500))
    # center
    b.append(shield(cx, cy - 46, 40, YELLOW))
    b.append(t(cx, cy + 34, "THE LLM SUGGESTS.", 20, TEXT, 800, "middle", extra='letter-spacing="1.5"'))
    b.append(t(cx, cy + 62, "THE CODE DECIDES.", 20, YELLOW, 800, "middle", extra='letter-spacing="1.5"'))
    b.append(t(cx, cy + 90, "22 unit tests, including a prompt-injection case", 13, DIM, 500, "middle"))
    # blocked branch from node 4 (bottom)
    by = cy + ry
    b.append(f'<path d="M{cx + 140},{by + 20} C{cx + 200},{by + 20} {cx + 205},{by + 52} {cx + 252},{by + 52}" stroke="{RED}" stroke-width="2.2" fill="none" stroke-dasharray="6 5" marker-end="url(#arRed)"/>')
    b.append(rect(cx + 256, by + 30, 330, 46, RED, RED, 23, 1.2, 'fill-opacity="0.10" stroke-opacity="0.6"'))
    b.append(t(cx + 421, by + 59, "blocked → ALERT_ONLY: a human gets the diagnosis", 13, RED, 700, "middle"))
    return svg(W, H, "\n".join(b), "The self-healing loop: detect, collect evidence, ask Nova Pro, guardrails, act, verify")


for name, fn in [("banner.svg", banner), ("architecture.svg", architecture), ("heal-loop.svg", loop)]:
    (OUT / name).write_text(fn(), encoding="utf-8")
    print("wrote", OUT / name)
