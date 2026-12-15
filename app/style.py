"""Look and feel for the planner: a shop control room (deep navy, one amber accent).

Pure CSS and inline SVG: no libraries, no network calls. The hero wheel turns slowly and stops
completely when the visitor's system asks for reduced motion.
"""
import math

NAVY, SURFACE, SURFACE2 = "#0b1626", "#12243b", "#172f4d"
TEXT, MUTED, AMBER, GRID = "#e8eef6", "#9db0c6", "#f2a93b", "#24405f"
STATUS = {"On track": "#3ecfb0", "At risk": "#f2a93b", "Late": "#ff6b6b"}
SYMBOL = {"On track": "circle", "At risk": "diamond", "Late": "square"}  # shape + colour, never colour alone

CSS = f"""
<style>
.block-container {{ max-width: 1280px; padding-top: 1.2rem; padding-bottom: 4rem; }}
header[data-testid="stHeader"] {{ background: transparent; }}
:focus-visible {{ outline: 2px solid {AMBER} !important; outline-offset: 2px; }}

/* hero */
.hero {{ display:flex; align-items:center; justify-content:space-between; gap:2rem; flex-wrap:wrap;
  padding: 1.6rem 1.8rem; margin-bottom: 1.1rem; border:1px solid {GRID}; border-radius: 18px;
  background: radial-gradient(120% 140% at 85% 0%, #1b3a5f 0%, {SURFACE} 45%, {NAVY} 100%); }}
.hero > div:first-child {{ flex: 1 1 20rem; min-width: 0; }}
.hero .kicker {{ color:{AMBER}; font-size:.78rem; letter-spacing:.18em; text-transform:uppercase; font-weight:600; }}
.hero .h {{ color:{TEXT}; font-weight:700; margin:.35rem 0 .5rem; padding:0; font-size: clamp(1.9rem, 4.2vw, 3rem); line-height:1.05; letter-spacing:-.01em; }}
.hero .h span {{ color:{AMBER}; }}
.hero p {{ margin:0; color:{MUTED}; max-width: 46rem; font-size:1rem; line-height:1.5; }}
.hero .note {{ margin-top:.7rem; font-size:.82rem; color:{MUTED}; border-left:3px solid {AMBER}; padding-left:.7rem; }}
.stage {{ perspective: 900px; width: 170px; height: 170px; flex: 0 0 auto; }}
.wheel {{ width:100%; height:100%; transform: rotateY(-20deg) rotateX(9deg); transition: transform .5s ease;
  filter: drop-shadow(0 14px 22px rgba(0,0,0,.55)); }}
.stage:hover .wheel {{ transform: rotateY(-6deg) rotateX(3deg); }}
.wheel .blades {{ transform-origin: 100px 100px; animation: spin 48s linear infinite; }}
@keyframes spin {{ to {{ transform: rotate(360deg); }} }}
@media (prefers-reduced-motion: reduce) {{
  .wheel .blades {{ animation: none; }}
  .wheel {{ transition: none; }}
}}

/* counter strip */
.strip {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap:.8rem; margin: 0 0 1.2rem; }}
.kpi {{ background:{SURFACE}; border:1px solid {GRID}; border-top:4px solid var(--c, {MUTED}); border-radius:12px;
  padding:.85rem 1rem .8rem; position:relative; }}
.kpi .idx {{ position:absolute; right:.8rem; top:.7rem; font-size:.7rem; color:{MUTED}; letter-spacing:.08em; }}
.kpi .lab {{ padding-right:3rem; font-size:.78rem; text-transform:uppercase; letter-spacing:.1em; color:{MUTED}; }}
.kpi .num {{ font-size:2.3rem; font-weight:700; line-height:1.1; color:var(--c, {TEXT}); font-variant-numeric: tabular-nums; }}
.kpi .sub {{ font-size:.8rem; color:{MUTED}; }}

/* tabs and headings */
button[data-baseweb="tab"] {{ font-size:1rem; padding: .7rem 1rem; }}
h2, h3 {{ letter-spacing:-.005em; }}
[data-testid="stSidebar"] {{ border-right:1px solid {GRID}; }}
[data-testid="stSidebar"] h2 {{ font-size:.85rem; letter-spacing:.16em; text-transform:uppercase; color:{AMBER}; }}
[data-testid="stDataFrame"] {{ border:1px solid {GRID}; border-radius:12px; overflow:hidden; }}
.legend {{ display:flex; gap:1.2rem; flex-wrap:wrap; color:{MUTED}; font-size:.85rem; margin:.2rem 0 .6rem; }}
.legend b {{ color:{TEXT}; font-weight:600; }}
@media (max-width: 640px) {{
  .hero {{ padding:1.1rem; justify-content:center; }} .stage {{ width:120px; height:120px; margin:0 auto; }}
  .kpi .num {{ font-size:1.9rem; }}
}}
</style>
"""


def _blade(i: int, n: int) -> str:
    return (f'<path d="M0 -34 C16 -58 25 -84 8 -98 L-3 -98 C9 -80 5 -58 -7 -34 Z" '
            f'transform="translate(100 100) rotate({i * 360 / n:.1f})" fill="url(#bl)" stroke="#0b1626" stroke-width=".6"/>')


def hero_html() -> str:
    n = 18
    blades = "".join(_blade(i, n) for i in range(n))
    rings = "".join(f'<circle cx="100" cy="100" r="{r}" fill="none" stroke="#24405f" stroke-width="1"/>' for r in (40, 66, 92))
    ticks = "".join(
        f'<line x1="{100 + 96 * math.cos(math.radians(a)):.1f}" y1="{100 + 96 * math.sin(math.radians(a)):.1f}" '
        f'x2="{100 + 100 * math.cos(math.radians(a)):.1f}" y2="{100 + 100 * math.sin(math.radians(a)):.1f}" '
        f'stroke="#f2a93b" stroke-width="1.4"/>' for a in range(0, 360, 30))
    svg = (f'<svg class="wheel" viewBox="0 0 200 200" aria-hidden="true" focusable="false">'
           f'<defs><linearGradient id="bl" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f2a93b"/>'
           f'<stop offset="1" stop-color="#2a4a73"/></linearGradient></defs>'
           f'<circle cx="100" cy="100" r="100" fill="#0e1d31"/>{rings}{ticks}'
           f'<g class="blades">{blades}</g>'
           f'<circle cx="100" cy="100" r="30" fill="#0b1626" stroke="#f2a93b" stroke-width="2"/>'
           f'<circle cx="100" cy="100" r="9" fill="#f2a93b"/></svg>')
    return (f'<section class="hero" aria-label="Planner overview"><div>'
            f'<div class="kicker">Engine shop planning demo</div>'
            f'<div class="h" role="heading" aria-level="1">Material <span>Readiness</span> Planner</div>'
            f'<p>From a remaining-life forecast to a kit-ready date with a range: which engines come in, '
            f'and will the parts be here when the shop needs them?</p>'
            f'<div class="note">Real engine forecast, simulated parts and suppliers. '
            f'A planning demo, not Emirates or any shop&rsquo;s data.</div></div>'
            f'<div class="stage">{svg}</div></section>')


def kpi_strip(items) -> str:
    """items: (label, value, sub, colour or None)."""
    cards = []
    for i, (lab, val, sub, col) in enumerate(items, 1):
        style = f' style="--c:{col}"' if col else ""
        cards.append(f'<div class="kpi"{style}><span class="idx">{i:02d}/{len(items):02d}</span>'
                     f'<div class="lab">{lab}</div><div class="num">{val}</div><div class="sub">{sub}</div></div>')
    return f'<div class="strip" role="group" aria-label="Plan summary">{"".join(cards)}</div>'


def legend_html() -> str:
    return ('<div class="legend" role="note"><span><b>&#9679; On track</b> (circle)</span>'
            '<span><b>&#9670; At risk</b> (diamond)</span><span><b>&#9632; Late</b> (square)</span>'
            '<span>Dot = forecast induction, bar = 80% band, dashed line = planning date</span></div>')


def style_fig(fig, height=None):
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color=TEXT, size=13), margin=dict(l=10, r=10, t=10, b=10),
                      legend=dict(orientation="h", y=1.04, x=0, bgcolor="rgba(0,0,0,0)"))
    fig.update_xaxes(gridcolor=GRID, zerolinecolor=GRID)
    fig.update_yaxes(gridcolor=GRID, zerolinecolor=GRID)
    if height:
        fig.update_layout(height=height)
    return fig
