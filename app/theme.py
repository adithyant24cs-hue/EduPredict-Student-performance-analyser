"""
theme.py - the look of EduPredict (Phase 17b: design upgrade).

Only appearance lives here: colours, CSS, and small HTML building blocks (hero banner, stat cards,
risk meter, step cards). No prediction or analysis logic. Every piece of text that can come from a
student's data is escaped with html.escape before it is placed in HTML.
"""
from html import escape

import streamlit as st

PALETTE = {
    "navy": "#10244A",
    "blue": "#2F6FED",
    "teal": "#12B5A6",
    "green": "#1E9E63",
    "amber": "#F2A81D",
    "red": "#E5484D",
    "ink": "#1B2430",
    "muted": "#5B6B80",
}
CHART_COLORS = ["#2F6FED", "#12B5A6", "#F2A81D", "#E5484D", "#7C5CFA", "#1E9E63"]

_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"], .stMarkdown, button, input, textarea, select {
    font-family: 'Inter', 'Segoe UI', system-ui, sans-serif;
}
.stApp { background: linear-gradient(180deg, #F5F8FD 0%, #EEF3FB 100%); }
#MainMenu, footer { visibility: hidden; }
.block-container { padding-top: 2rem; padding-bottom: 3rem; max-width: 1250px; animation: ep-fade .45s ease; }
@keyframes ep-fade { from {opacity:0; transform:translateY(8px);} to {opacity:1; transform:none;} }

h1, h2, h3 { color: #10244A; letter-spacing: -0.01em; }
h2, h3 { font-weight: 700; }

/* ---------- sidebar ---------- */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0B1B3A 0%, #12306A 100%);
}
section[data-testid="stSidebar"] p, section[data-testid="stSidebar"] span,
section[data-testid="stSidebar"] label, section[data-testid="stSidebar"] div,
section[data-testid="stSidebar"] small { color: #E6EEFB; }
section[data-testid="stSidebar"] hr { border-color: rgba(255,255,255,.18); }
section[data-testid="stSidebar"] div[role="radiogroup"] label {
    padding: 9px 12px; border-radius: 10px; margin-bottom: 4px; transition: background .15s;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover { background: rgba(255,255,255,.12); }
section[data-testid="stSidebar"] .stButton button {
    width: 100%; background: rgba(255,255,255,.10); color: #FFFFFF;
    border: 1px solid rgba(255,255,255,.35); border-radius: 10px;
}
section[data-testid="stSidebar"] .stButton button:hover { background: rgba(255,255,255,.22); }
.ep-brand { display:flex; align-items:center; gap:12px; padding: 6px 4px 14px 4px; }
.ep-brand-logo { width:44px; height:44px; border-radius:12px; display:flex; align-items:center;
    justify-content:center; font-size:24px; background: linear-gradient(135deg,#2F6FED,#12B5A6);
    box-shadow: 0 6px 16px rgba(18,181,166,.35); }
.ep-brand-name { font-size:20px; font-weight:800; color:#FFFFFF !important; line-height:1.1; }
.ep-brand-tag { font-size:11px; color:#9FB4D6 !important; letter-spacing:.04em; text-transform:uppercase; }

/* ---------- hero ---------- */
.ep-hero { position:relative; overflow:hidden; border-radius:22px; padding:44px 44px 38px 44px;
    color:#FFFFFF; background: linear-gradient(120deg,#0B1B3A 0%,#1B4DB3 55%,#12B5A6 120%);
    box-shadow: 0 18px 40px rgba(16,36,74,.25); margin-bottom: 26px; }
.ep-hero:before { content:""; position:absolute; right:-80px; top:-80px; width:320px; height:320px;
    border-radius:50%; background: radial-gradient(circle, rgba(255,255,255,.22), rgba(255,255,255,0) 70%); }
.ep-hero:after { content:""; position:absolute; left:42%; bottom:-120px; width:300px; height:300px;
    border-radius:50%; background: radial-gradient(circle, rgba(18,181,166,.35), rgba(18,181,166,0) 70%); }
.ep-hero * { position:relative; z-index:1; }
.ep-hero-kicker { font-size:13px; font-weight:600; letter-spacing:.14em; text-transform:uppercase; color:#BFE8E3; }
.ep-hero h1 { color:#FFFFFF !important; font-size:46px; font-weight:800; margin:6px 0 10px 0; line-height:1.1; }
.ep-hero p { color:#DCE7F8; font-size:18px; max-width:720px; margin:0 0 20px 0; line-height:1.5; }
.ep-badges { display:flex; flex-wrap:wrap; gap:10px; }
.ep-badge { background:rgba(255,255,255,.14); border:1px solid rgba(255,255,255,.28); color:#FFFFFF;
    padding:6px 14px; border-radius:999px; font-size:13px; font-weight:600; backdrop-filter: blur(4px); }

/* ---------- page header ---------- */
.ep-pagehead { display:flex; align-items:center; gap:16px; padding:18px 22px; margin-bottom:18px;
    background:#FFFFFF; border:1px solid #DDE6F3; border-radius:16px; box-shadow:0 4px 14px rgba(16,36,74,.06);
    border-left:6px solid #2F6FED; }
.ep-pagehead-icon { font-size:30px; width:54px; height:54px; display:flex; align-items:center;
    justify-content:center; border-radius:14px; background:linear-gradient(135deg,#E6EEFF,#DDF6F3); }
.ep-pagehead h1 { font-size:26px; margin:0; padding:0; line-height:1.2; }
.ep-pagehead p { margin:3px 0 0 0; color:#5B6B80; font-size:14.5px; }

/* ---------- section titles ---------- */
.ep-section { display:flex; align-items:center; gap:10px; margin:30px 0 12px 0; }
.ep-section span.bar { width:5px; height:24px; border-radius:4px; background:linear-gradient(#2F6FED,#12B5A6); }
.ep-section h3 { margin:0; padding:0; font-size:20px; }

/* ---------- stat cards ---------- */
.ep-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:16px; margin-bottom:14px; }
.ep-stat { background:#FFFFFF; border:1px solid #DDE6F3; border-radius:16px; padding:18px 20px;
    box-shadow:0 4px 14px rgba(16,36,74,.06); transition:transform .18s, box-shadow .18s; position:relative; overflow:hidden; }
.ep-stat:hover { transform:translateY(-4px); box-shadow:0 12px 26px rgba(16,36,74,.14); }
.ep-stat:before { content:""; position:absolute; left:0; top:0; right:0; height:4px; background:var(--tone,#2F6FED); }
.ep-stat-label { font-size:12.5px; font-weight:600; color:#5B6B80; text-transform:uppercase; letter-spacing:.06em; }
.ep-stat-value { font-size:32px; font-weight:800; color:#10244A; margin:6px 0 2px 0; line-height:1.15; word-break:break-word; }
.ep-stat-note { font-size:13px; color:#5B6B80; }

/* ---------- step / feature cards ---------- */
.ep-card { background:#FFFFFF; border:1px solid #DDE6F3; border-radius:16px; padding:20px 20px 18px 20px;
    box-shadow:0 4px 14px rgba(16,36,74,.06); transition:transform .18s, box-shadow .18s; }
.ep-card:hover { transform:translateY(-4px); box-shadow:0 12px 26px rgba(16,36,74,.14); }
.ep-card-num { width:34px; height:34px; border-radius:50%; background:linear-gradient(135deg,#2F6FED,#12B5A6);
    color:#FFFFFF; font-weight:800; display:flex; align-items:center; justify-content:center; margin-bottom:10px; }
.ep-card-icon { font-size:28px; margin-bottom:6px; }
.ep-card h4 { margin:0 0 6px 0; font-size:16.5px; color:#10244A; }
.ep-card p { margin:0; color:#4A5A6E; font-size:14px; line-height:1.5; }

/* ---------- risk meter ---------- */
.ep-risk { background:#FFFFFF; border:1px solid #DDE6F3; border-radius:18px; padding:22px 26px 18px 26px;
    box-shadow:0 4px 14px rgba(16,36,74,.06); margin:6px 0 14px 0; }
.ep-risk-top { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:10px; }
.ep-risk-pill { color:#FFFFFF; font-weight:800; font-size:15px; padding:6px 18px; border-radius:999px; }
.ep-risk-score { font-size:44px; font-weight:800; color:#10244A; line-height:1; }
.ep-risk-score small { font-size:14px; color:#5B6B80; font-weight:600; margin-left:8px; }
.ep-meter { position:relative; display:flex; height:16px; border-radius:999px; overflow:visible; margin:22px 0 8px 0; }
.ep-meter .seg-low { background:#1E9E63; border-radius:999px 0 0 999px; }
.ep-meter .seg-mid { background:#F2A81D; }
.ep-meter .seg-high { background:#E5484D; border-radius:0 999px 999px 0; }
.ep-marker { position:absolute; top:-7px; width:6px; height:30px; background:#10244A; border-radius:4px;
    transform:translateX(-50%); box-shadow:0 0 0 3px #FFFFFF, 0 2px 8px rgba(0,0,0,.35); }
.ep-meter-labels { display:flex; font-size:12px; color:#5B6B80; font-weight:600; }

/* ---------- recommendation cards ---------- */
.ep-rec { background:#FFFFFF; border:1px solid #DDE6F3; border-left:6px solid var(--tone,#2F6FED);
    border-radius:14px; padding:16px 20px; margin-bottom:12px; box-shadow:0 3px 10px rgba(16,36,74,.05); }
.ep-rec-head { display:flex; align-items:center; gap:10px; flex-wrap:wrap; }
.ep-rec-tag { background:var(--tone,#2F6FED); color:#FFFFFF; font-size:11.5px; font-weight:800;
    padding:3px 10px; border-radius:999px; letter-spacing:.05em; text-transform:uppercase; }
.ep-rec-title { font-weight:700; color:#10244A; font-size:16px; }
.ep-rec-action { margin:8px 0 4px 0; color:#1B2430; font-size:14.5px; line-height:1.5; }
.ep-rec-why { color:#5B6B80; font-size:13px; }

/* ---------- native Streamlit widgets ---------- */
div[data-testid="stMetric"] { background:#FFFFFF; border:1px solid #DDE6F3; border-top:4px solid #2F6FED;
    padding:14px 18px; border-radius:14px; box-shadow:0 3px 10px rgba(16,36,74,.06); }
div[data-testid="stMetricValue"] { font-weight:800; color:#10244A; }
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primary"], .stDownloadButton button {
    background:linear-gradient(120deg,#2F6FED,#12B5A6); color:#FFFFFF; border:none; border-radius:12px;
    font-weight:700; padding:.55rem 1.4rem; box-shadow:0 6px 16px rgba(47,111,237,.35); }
.stButton button[kind="primary"]:hover, .stFormSubmitButton button[kind="primary"]:hover,
.stDownloadButton button:hover { filter:brightness(1.07); transform:translateY(-1px); color:#FFFFFF; }
div[data-testid="stForm"] { background:#FFFFFF; border:1px solid #DDE6F3; border-radius:18px; padding:18px 22px; }
div[data-testid="stFileUploader"] section { border:2px dashed #9DB7E8; border-radius:16px; background:#F7FAFF; }
div[data-testid="stPlotlyChart"] { background:#FFFFFF; border:1px solid #DDE6F3; border-radius:16px;
    padding:8px; box-shadow:0 3px 10px rgba(16,36,74,.05); }
div[data-testid="stDataFrame"] { border-radius:12px; overflow:hidden; border:1px solid #DDE6F3; }
button[data-baseweb="tab"] { font-weight:700; }
div[data-testid="stExpander"] { background:#FFFFFF; border-radius:14px; border:1px solid #DDE6F3; }
.ep-footer { text-align:center; color:#7A8AA0; font-size:12.5px; margin-top:42px; padding-top:16px;
    border-top:1px solid #DDE6F3; }

@media (max-width: 700px) {
    .ep-hero { padding:28px 22px; } .ep-hero h1 { font-size:32px; } .ep-hero p { font-size:15.5px; }
}
</style>
"""

_TONES = {"blue": PALETTE["blue"], "teal": PALETTE["teal"], "green": PALETTE["green"],
          "amber": PALETTE["amber"], "red": PALETTE["red"], "navy": PALETTE["navy"]}


def inject_css():
    """Adds the EduPredict look to the page. Call once per run, near the top of the app."""
    st.markdown(_CSS, unsafe_allow_html=True)


def _html(markup: str):
    st.markdown(markup, unsafe_allow_html=True)


def style_figure(fig):
    """Gives a Plotly figure the app's font and colours. Never raises: a chart must still draw."""
    try:
        fig.update_layout(font=dict(family="Inter, Segoe UI, sans-serif", color=PALETTE["ink"]),
                          colorway=CHART_COLORS)
    except Exception:
        pass
    return fig


def sidebar_brand():
    st.sidebar.markdown(
        '<div class="ep-brand"><div class="ep-brand-logo">🎓</div><div>'
        '<div class="ep-brand-name">EduPredict</div>'
        '<div class="ep-brand-tag">Student success insights</div></div></div>',
        unsafe_allow_html=True)


def hero(title, subtitle, badges=(), kicker=""):
    """The big banner at the top of the home page."""
    badge_html = "".join(f'<span class="ep-badge">{escape(str(b))}</span>' for b in badges)
    kicker_html = f'<div class="ep-hero-kicker">{escape(kicker)}</div>' if kicker else ""
    _html(f'<div class="ep-hero">{kicker_html}<h1>{escape(title)}</h1><p>{escape(subtitle)}</p>'
          f'<div class="ep-badges">{badge_html}</div></div>')


def page_header(title, subtitle="", icon="📊"):
    sub = f"<p>{escape(subtitle)}</p>" if subtitle else ""
    _html(f'<div class="ep-pagehead"><div class="ep-pagehead-icon">{escape(icon)}</div>'
          f'<div><h1>{escape(title)}</h1>{sub}</div></div>')


def section(title):
    _html(f'<div class="ep-section"><span class="bar"></span><h3>{escape(title)}</h3></div>')


def stat_cards(items):
    """items: list of dicts with label, value, and optional note and tone (blue/teal/green/amber/red)."""
    cards = []
    for item in items:
        tone = _TONES.get(item.get("tone", "blue"), PALETTE["blue"])
        note = f'<div class="ep-stat-note">{escape(str(item["note"]))}</div>' if item.get("note") else ""
        cards.append(f'<div class="ep-stat" style="--tone:{tone}">'
                     f'<div class="ep-stat-label">{escape(str(item["label"]))}</div>'
                     f'<div class="ep-stat-value">{escape(str(item["value"]))}</div>{note}</div>')
    _html(f'<div class="ep-grid">{"".join(cards)}</div>')


def info_cards(items, numbered=False):
    """items: list of dicts with title, text and (if not numbered) icon. Shown as a responsive grid."""
    cards = []
    for number, item in enumerate(items, start=1):
        top = (f'<div class="ep-card-num">{number}</div>' if numbered
               else f'<div class="ep-card-icon">{escape(item.get("icon", ""))}</div>')
        cards.append(f'<div class="ep-card">{top}<h4>{escape(item["title"])}</h4>'
                     f'<p>{escape(item["text"])}</p></div>')
    _html(f'<div class="ep-grid">{"".join(cards)}</div>')


def risk_meter(probability, threshold, low_below, level):
    """Low / Medium / High bar with a marker at the model's score. Zones follow the app's risk bands."""
    probability = min(max(float(probability), 0.0), 1.0)
    low = min(max(float(low_below), 0.0), 1.0) * 100
    alert = min(max(float(threshold), 0.0), 1.0) * 100
    color = {"Low": PALETTE["green"], "Medium": PALETTE["amber"], "High": PALETTE["red"]}.get(level, PALETTE["blue"])
    _html(
        '<div class="ep-risk"><div class="ep-risk-top">'
        f'<div class="ep-risk-score">{probability * 100:.0f}%<small>model dropout score</small></div>'
        f'<div class="ep-risk-pill" style="background:{color}">{escape(str(level))} risk</div></div>'
        '<div class="ep-meter">'
        f'<div class="seg-low" style="width:{low:.1f}%"></div>'
        f'<div class="seg-mid" style="width:{max(alert - low, 0):.1f}%"></div>'
        f'<div class="seg-high" style="width:{max(100 - alert, 0):.1f}%"></div>'
        f'<div class="ep-marker" style="left:{probability * 100:.1f}%"></div></div>'
        '<div class="ep-meter-labels">'
        f'<div style="width:{low:.1f}%">Low</div>'
        f'<div style="width:{max(alert - low, 0):.1f}%">Medium</div>'
        f'<div style="width:{max(100 - alert, 0):.1f}%">High (alert at {alert:.0f}%)</div></div></div>')


def recommendation_card(number, priority, title, action, reason):
    tone = {"High": PALETTE["red"], "Medium": PALETTE["amber"]}.get(priority, PALETTE["blue"])
    _html(f'<div class="ep-rec" style="--tone:{tone}"><div class="ep-rec-head">'
          f'<span class="ep-rec-tag">{escape(str(priority))}</span>'
          f'<span class="ep-rec-title">{number}. {escape(str(title))}</span></div>'
          f'<div class="ep-rec-action">{escape(str(action))}</div>'
          f'<div class="ep-rec-why">Why: {escape(str(reason))}</div></div>')


def footer():
    _html('<div class="ep-footer">EduPredict · a screening aid for teachers and counsellors, '
          'not a final verdict · Dataset: UCI "Predict Students\' Dropout and Academic Success" '
          '(CC BY 4.0) · Data stays in your browser session</div>')