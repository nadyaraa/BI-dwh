"""BI-DW-001 | PT Bahari Nusantara
Dashboard Streamlit: pemantauan risiko Selat Hormuz dan aktivitas pelabuhan.

Alur data: stg -> cln -> dw -> mart -> dashboard. Angka dibaca dari schema mart; halaman Tata Kelola juga membaca stg.
Koneksi database dari .env: DB_USER, DB_PASSWORD, DB_NAME, DB_HOST, DB_PORT, DB_SSLMODE (opsional).
"""

import html
import logging
import os
from datetime import timedelta

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()

log = logging.getLogger("bidw")
DEBUG = os.getenv("APP_DEBUG") == "1"

# Ikon tab browser
_LOGO_PNG = os.path.join(os.path.dirname(os.path.abspath(globals().get("__file__", "app.py"))), "assets", "logo.png")

st.set_page_config(
    page_title="BI-DW-001 | PT Bahari Nusantara",
    page_icon=_LOGO_PNG if os.path.exists(_LOGO_PNG) else None,
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---- Warna ----
FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif'
INK = "#191919"
MUTED = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
SURFACE = "#ffffff"
PAGE = "#f9f9f9"
NAVY = "#0e3d7e"

BLUE = "#257de0"
ORANGE = "#f47230"
AQUA = "#00b894"
YELLOW = "#f2a600"
MAGENTA = "#ee7fac"
GREEN = "#008a17"
CAT = [BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN]
DEEMPH = "#c9c9c9"    # abu-abu konteks
BLUE_LIGHT = "#9dc8f7"
SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]

YEAR_COLORS = {y: CAT[i] for i, y in enumerate([2019, 2020, 2021, 2022, 2023, 2024])}
MONTHS_ID = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
UNIDENTIFIED = {"hidden", "hidden/private", "global port", "unknown", "n/a", "-", "nan", ""}


PAGES = [
    "  Biaya & Risiko Transit",
    "  Paparan Aset & Tujuan",
    "  Aktivitas Pelabuhan",
    "  Lalu Lintas Hormuz",
    "  Tata Kelola Data",
    "  Bantuan",
]
HELP_IDX = 5          # indeks halaman Bantuan
NAV_COLORS = [ORANGE, AQUA, YELLOW, MAGENTA, BLUE_LIGHT, "#cfd8e6"]
# Ikon garis 24x24 untuk mask CSS
NAV_ICONS = [
    "<path d='M12 3 L22 20 H2 Z M12 10 V14 M12 17 V17.6'/>",
    "<path d='M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z'/><circle cx='12' cy='10' r='2.5'/>",
    "<circle cx='12' cy='5' r='2'/><path d='M12 7v14M8 11h8M4 14a8 8 0 0 0 16 0'/>",
    "<path d='M12 3v10M12 3l6 9h-6M3 20c2 1.6 4 1.6 6 0s4-1.6 6 0 4 1.6 6 0'/>",
    "<path d='M12 3l8 3v6c0 4.5-3.2 7.8-8 9-4.8-1.2-8-4.5-8-9V6z M8.5 12l2.5 2.5L16 9'/>",
    "<circle cx='12' cy='12' r='9'/><path d='M9.5 9.5a2.5 2.5 0 1 1 3.6 2.2c-.8.5-1.1 1-1.1 1.8M12 17v.5'/>",
]


def nav_css(active):
    from urllib.parse import quote
    out = [
        '[class*="st-key-nav_"], [class*="st-key-nav_"] > div, [class*="st-key-nav_"] [data-testid="stButton"]'
        ' { width: 100% !important; }',
        '[class*="st-key-nav_"] button { background: transparent; border: 1px solid transparent; border-left: 4px solid transparent;'
        ' border-radius: 10px; padding: 9px 10px 9px 7px !important; width: 100% !important; min-width: 100%; justify-content: flex-start !important;'
        ' text-align: left !important; box-shadow: none; }',
        '[class*="st-key-nav_"] button > div, [class*="st-key-nav_"] button [data-testid="stMarkdownContainer"]'
        ' { width: 100% !important; justify-content: flex-start !important; text-align: left !important; margin: 0 !important; }',
        '[class*="st-key-nav_"] button:hover, [class*="st-key-nav_"] button:active, [class*="st-key-nav_"] button:focus'
        ' { background: rgba(255,255,255,.14) !important; box-shadow: none !important; outline: none !important; }',
        '[class*="st-key-nav_"] button p { color: #e8f1fd !important; font-size: .9rem; margin: 0; text-align: left; }',
        '[class*="st-key-nav_"] button p::before { content: ""; display: inline-block; width: 1.05rem; height: 1.05rem;'
        ' margin-right: 9px; vertical-align: -3px; }',
        '.st-key-reload button { background: %s; border: none; width: 100%%; border-radius: 10px; }' % AQUA,
        '.st-key-reload button:hover { background: #00d1a8; }',
        '.st-key-reload button p { color: #04352b !important; font-weight: 700; }',
    ]
    for i, (paths, color) in enumerate(zip(NAV_ICONS, NAV_COLORS)):
        svg = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' "
               "stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>" + paths + "</svg>")
        uri = 'url("data:image/svg+xml,' + quote(svg, safe="") + '")'
        out.append('.st-key-nav_%d button p::before { background-color: %s; -webkit-mask: %s center / contain no-repeat;'
                   ' mask: %s center / contain no-repeat; }' % (i, color, uri, uri))
    sel = ", ".join('.st-key-nav_%d button%s' % (active, ps) for ps in ("", ":hover", ":focus", ":active", ":focus-visible"))
    out.append(sel + ' { background: rgba(255,255,255,.14) !important; border-top-color: transparent !important;'
               ' border-right-color: transparent !important; border-bottom-color: transparent !important;'
               ' border-left: 4px solid %s !important; }' % NAV_COLORS[active])
    out.append('.st-key-nav_%d button p { color: #ffffff !important; font-weight: 700; }' % active)
    return "<style>" + "\n".join(out) + "</style>"

# Logo cadangan (SVG) bila assets/logo_dshb.png tidak ada
LOGO_SVG = """
<svg class="logo" viewBox="0 0 48 48" width="{s}" height="{s}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Logo PT Bahari Nusantara">
  <rect width="48" height="48" rx="12" fill="#00b894"/>
  <path d="M9 14 Q24 2 39 12" fill="none" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round" stroke-dasharray="1 3.4"/>
  <circle cx="9" cy="14" r="2" fill="#ffffff"/>
  <circle cx="39" cy="12" r="2.4" fill="#0e3d7e" stroke="#ffffff" stroke-width="1.4"/>
  <rect x="16" y="16" width="7.5" height="7" rx="1" fill="#d9f5ee"/>
  <rect x="24.5" y="16" width="7.5" height="7" rx="1" fill="#ffffff"/>
  <rect x="11" y="23.5" width="7.5" height="6.5" rx="1" fill="#ffffff"/>
  <rect x="19.5" y="23.5" width="7.5" height="6.5" rx="1" fill="#f47230"/>
  <rect x="28" y="23.5" width="7.5" height="6.5" rx="1" fill="#ffffff"/>
  <rect x="36.5" y="21" width="4" height="9" rx="1" fill="#0e3d7e"/>
  <path d="M7 30.5 H41 L37 37 H11 Z" fill="#0e3d7e"/>
  <path d="M7 42 q4.5 -4 9 0 t9 0 t9 0 t9 0" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round"/>
</svg>
"""


def html_block(markup):
    """Hapus indentasi dan baris kosong agar Markdown tidak menganggap HTML sebagai blok kode."""
    return "".join(line.strip() for line in markup.splitlines())


@st.cache_resource
def _logo_data_uri():
    """Logo header dan sidebar (assets/logo_dshb.png) sebagai data URI, diperkecil ke 160 px."""
    import base64, io
    path = os.path.join(_BASE_DIR, "assets", "logo_dshb.png")
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError:
        return None
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(raw)).convert("RGBA")
        if max(im.size) > 160:
            im.thumbnail((160, 160), Image.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="PNG", optimize=True)
            raw = buf.getvalue()
    except Exception:
        pass
    return "data:image/png;base64," + base64.b64encode(raw).decode("ascii")


def logo(size=44):
    uri = _logo_data_uri()
    if uri:
        return (f'<img class="logo" src="{uri}" width="{size}" height="{size}" alt="Logo PT Bahari Nusantara" '
                f'style="display:block;border-radius:{size * 0.25:.0f}px">')
    return html_block(LOGO_SVG.replace("{s}", str(size)))


_BASE_DIR = os.path.dirname(os.path.abspath(globals().get("__file__", "app.py")))


def _png_uri(name):
    """Data URI gambar di assets/; kosong bila tidak ada."""
    import base64
    try:
        with open(os.path.join(_BASE_DIR, "assets", name), "rb") as fh:
            return "data:image/png;base64," + base64.b64encode(fh.read()).decode("ascii")
    except OSError:
        return ""


_LOADER_URI = _png_uri("logo_black.png")

CSS = f"""
<style>
.stApp {{ background: linear-gradient(155deg, #e9f1fc 0%, #f5f8fc 38%, #fdf4ec 100%); background-attachment: fixed; }}
header[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ padding-top: 3.6rem; padding-bottom: 3rem; max-width: 1380px; }}
footer {{ visibility: hidden; }}
div[data-testid="stVerticalBlockBorderWrapper"] {{ background: rgba(255,255,255,.92); border-radius: 18px;
    border-color: rgba(14,61,126,.10); box-shadow: 0 6px 22px rgba(14,61,126,.08); }}

/* ---------- Sidebar ---------- */
[data-testid="stSidebar"], [data-testid="stSidebar"] > div:first-child {{ background: linear-gradient(185deg, #0e3d7e 0%, #0a2c5e 100%); }}
[data-testid="stSidebar"] * {{ color: #e8f1fd; }}
[data-testid="stSidebar"] > div:first-child {{ position: relative; }}
/* Scroll sidebar */
[data-testid="stSidebar"] {{ overflow: visible; }}
[data-testid="stSidebar"] > div:first-child, [data-testid="stSidebarContent"] {{
    height: 100vh; max-height: 100vh; overflow-y: auto !important; overflow-x: hidden; overscroll-behavior: contain; }}
[data-testid="stSidebarUserContent"] {{ padding-bottom: 2.5rem; }}
[data-testid="stSidebarContent"]::-webkit-scrollbar {{ width: 8px; }}
[data-testid="stSidebarContent"]::-webkit-scrollbar-thumb {{ background: rgba(255,255,255,.28); border-radius: 8px; }}
[data-testid="stSidebarHeader"] {{ position: absolute; top: 2.45rem; right: .6rem; z-index: 5; height: auto;
                                  min-height: 0; padding: 0; margin: 0; width: auto; }}
[data-testid="stSidebarUserContent"] {{ padding-top: 1.1rem !important; margin-top: 0; }}
[data-testid="stSidebarCollapseButton"] {{ margin: 0; }}
.brand {{ display: flex; align-items: center; gap: 12px; padding: 0 2.4rem 14px 0; min-height: 46px; }}
.brand .nm {{ font-size: 1.02rem; font-weight: 700; color: #ffffff !important; line-height: 1.2; }}
.brand .sb {{ font-size: .74rem; color: #a9cdf6 !important; line-height: 1.3; margin-top: 2px; }}
.sb-h {{ font-size: .7rem; letter-spacing: .08em; text-transform: uppercase; color: #8fbdf3 !important;
         margin: 16px 0 6px 2px; font-weight: 700; }}
.role {{ border-radius: 10px; padding: 8px 10px; margin-bottom: 6px; font-size: .78rem; line-height: 1.35;
         background: rgba(255,255,255,.08); border-left: 4px solid {NAV_COLORS[1]}; }}
.role b {{ color: #ffffff !important; }}
.role.o {{ border-left-color: {NAV_COLORS[0]}; }}
.role.a {{ border-left-color: {NAV_COLORS[4]}; }}

/* ---------- Header ---------- */
.hdr {{ position: relative; overflow: hidden; background: linear-gradient(115deg, #0e3d7e 0%, #0d5f94 52%, #00a98a 100%);
        border-radius: 20px; padding: 22px 28px 34px 28px; margin-bottom: 8px; box-shadow: 0 10px 28px rgba(14,61,126,.28);
        display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 18px; }}
.hdr::after {{ content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 46px; opacity: .22; pointer-events: none;
        background: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 240 40' preserveAspectRatio='none'%3E%3Cpath d='M0 20 q30 -22 60 0 t60 0 t60 0 t60 0 V40 H0Z' fill='white'/%3E%3C/svg%3E") repeat-x bottom / 240px 46px; }}
.hdr > * {{ position: relative; z-index: 1; }}
.hdr .logo {{ display: block; }}
.hdr .eyebrow {{ font-size: .76rem; color: #a9cdf6; line-height: 1.3; }}
.hdr .ttl {{ font-size: 1.65rem; letter-spacing: -.01em; font-weight: 700; color: #ffffff; line-height: 1.3; margin-top: 3px; }}
.hdr .desc {{ font-size: .9rem; color: #e3f0ff; line-height: 1.4; margin-top: 4px; }}
.hdr .badge {{ background: rgba(255,255,255,.16); border: 1px solid rgba(255,255,255,.22); border-radius: 14px; padding: 8px 14px; font-size: .8rem;
               color: #e8f1fd; line-height: 1.35; text-align: right; white-space: nowrap; }}
.hdr .badge b {{ color: #ffffff; font-size: .95rem; display: block; }}
.hdr-note {{ font-size: .78rem; color: {MUTED}; margin: 0 0 6px 4px; }}
.hdr-note .upd {{ display: block; margin-top: 2px; font-weight: 600; }}
.sb-upd {{ font-size: .75rem; line-height: 1.5; opacity: .85; margin: 2px 0 8px 2px; }}
.sb-err {{ color: #ffc9a8 !important; font-weight: 700; }}
@media (max-width: 900px) {{
  .hdr {{ grid-template-columns: auto 1fr; }}
  .hdr .badge {{ grid-column: 1 / -1; text-align: left; white-space: normal; }}
}}

/* ---------- Konten ---------- */
.sec {{ margin: 14px 0 8px 0; }}
.sec h2 {{ font-size: 1.12rem; font-weight: 700; margin: 0; color: {INK}; }}
.sec p {{ font-size: .85rem; color: {MUTED}; margin: 3px 0 0 0; }}
.kpi {{ position: relative; background: linear-gradient(135deg, #ffffff 0%, #eef4fc 100%); border: 1px solid rgba(14,61,126,.10);
        border-radius: 18px; padding: 16px 18px; box-shadow: 0 6px 18px rgba(14,61,126,.08);
        transition: transform .15s ease, box-shadow .15s ease; }}
.kpi:hover {{ transform: translateY(-2px); box-shadow: 0 10px 24px rgba(14,61,126,.14); }}
.kpi.warm {{ background: linear-gradient(135deg, #ffffff 0%, #fff0e6 100%); }}
.kpi.cool {{ background: linear-gradient(135deg, #ffffff 0%, #e8f1fe 100%); }}
.kpi.good {{ background: linear-gradient(135deg, #ffffff 0%, #e4f8f2 100%); }}
.kpi {{ box-sizing: border-box; height: 128px; padding-right: 92px; display: flex; flex-direction: column; justify-content: center; }}
.kpi .sub {{ display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }}
.kpi .ico {{ position: absolute; top: 50%; right: 18px; transform: translateY(-50%); width: 58px; height: 58px; border-radius: 18px;
            display: flex; align-items: center; justify-content: center; background: {NAVY}; box-shadow: 0 6px 14px rgba(14,61,126,.22); }}
.kpi.warm .ico {{ background: {ORANGE}; }}
.kpi.cool .ico {{ background: {BLUE}; }}
.kpi.good .ico {{ background: {AQUA}; }}
.kpi .ico svg {{ width: 30px; height: 30px; fill: none; stroke: #fff; stroke-width: 1.9; stroke-linecap: round; stroke-linejoin: round; }}
/* ---------- Hero ---------- */
.hero {{ display: grid; grid-template-columns: minmax(250px, 340px) 1fr; gap: 16px; margin: 6px 0 14px 0; }}
.hero-k {{ position: relative; overflow: hidden; border-radius: 22px; padding: 24px 26px; color: #fff;
          background: linear-gradient(145deg, #0e3d7e 0%, #0d6aa0 60%, #00b894 130%); box-shadow: 0 12px 30px rgba(14,61,126,.30);
          display: flex; flex-direction: column; justify-content: center; min-height: 190px; }}
.hero-k::after {{ content: ""; position: absolute; right: -40px; bottom: -40px; width: 190px; height: 190px; border-radius: 50%;
          background: rgba(255,255,255,.10); }}
.hero-k .hl {{ font-size: .86rem; color: #cfe6ff; font-weight: 600; }}
.hero-k .hv {{ font-size: 2.5rem; font-weight: 800; line-height: 1.1; margin: 6px 0 10px 0; letter-spacing: -.02em; }}
.hero-k .hp {{ display: inline-block; align-self: flex-start; background: rgba(255,255,255,.18); border-radius: 999px;
          padding: 4px 13px; font-size: .8rem; font-weight: 600; position: relative; z-index: 1; }}
.hero-k .hd {{ font-size: .78rem; color: #cfe6ff; margin-top: 10px; position: relative; z-index: 1; }}
.hero-t {{ display: flex; flex-direction: column; justify-content: center; background: rgba(255,255,255,.92); border: 1px solid rgba(14,61,126,.10); border-radius: 22px; padding: 22px 28px;
          box-shadow: 0 6px 22px rgba(14,61,126,.08); }}
.hero-t .q {{ font-size: 1.45rem; font-weight: 800; color: {INK}; line-height: 1.3; letter-spacing: -.01em; }}
.hero-t .q em {{ font-style: normal; color: {NAVY}; background: linear-gradient(transparent 62%, rgba(0,184,148,.28) 62%); }}
.hero-t .a b {{ color: {NAVY}; font-weight: 800; }}
.hero-t .a {{ font-size: .95rem; color: #333; line-height: 1.6; margin: 10px 0 12px 0; }}
.hero-t .c {{ display: flex; flex-wrap: wrap; gap: 8px; }}
.hero-t .c span {{ background: #eef4fc; border-radius: 999px; padding: 4px 12px; font-size: .78rem; color: {NAVY}; font-weight: 600; }}
.hero-t .c span.w {{ background: #fff0e6; color: #a8480f; }}
@media (max-width: 900px) {{ .hero {{ grid-template-columns: 1fr; }} }}
.kpi .lbl {{ font-size: .78rem; color: {MUTED}; font-weight: 600; }}
.kpi .val {{ font-size: 1.55rem; font-weight: 700; color: {INK}; line-height: 1.25; margin-top: 3px; }}
.kpi .sub {{ font-size: .76rem; color: {MUTED}; margin-top: 2px; }}
.strip {{ display: flex; flex-wrap: wrap; gap: 8px; margin: 10px 0 4px 0; }}
.chip {{ background: {SURFACE}; border: 1px solid rgba(11,11,11,.12); border-radius: 999px;
         padding: 5px 13px; font-size: .8rem; color: {MUTED}; }}
.chip b {{ color: {INK}; font-weight: 700; }}
.ph {{ display: flex; align-items: center; gap: 8px; margin-top: 2px; }}
.ph .pn {{ background: {NAVY}; color: #fff; border-radius: 50%; width: 22px; height: 22px; font-size: .75rem;
           display: inline-flex; align-items: center; justify-content: center; flex: 0 0 auto; }}
.ph .pt {{ font-weight: 700; font-size: .95rem; color: {INK}; }}
.sim {{ background: #fff3e6; color: #a8480f; border: 1px solid #f9c9a3; border-radius: 999px; padding: 1px 9px;
        font-size: .7rem; font-weight: 700; margin-left: 4px; }}
.ps {{ font-size: .8rem; color: {MUTED}; margin: 2px 0 6px 30px; }}
.ttab-w {{ border: 1px solid {GRID}; border-radius: 12px; overflow: hidden; background: {SURFACE}; margin: 4px 0 8px; }}
.ttab {{ width: 100%; border-collapse: collapse; font-size: .88rem; color: {INK}; }}
.ttab th {{ text-align: left; font-weight: 700; font-size: .78rem; color: {MUTED}; background: #f4f7fb;
            padding: 9px 14px; border-bottom: 1px solid {GRID}; }}
.ttab td {{ padding: 10px 14px; vertical-align: top; border-bottom: 1px solid {GRID}; line-height: 1.5;
            white-space: normal; overflow-wrap: anywhere; }}
.ttab tr:last-child td {{ border-bottom: none; }}
.ttab td:first-child {{ font-weight: 600; width: 24%; }}
.ins {{ background: {SURFACE}; border: 1px solid rgba(11,11,11,.10); border-radius: 12px; padding: 6px 18px; }}
.ins-row {{ display: grid; grid-template-columns: 150px 1fr; gap: 14px; padding: 10px 0; border-bottom: 1px solid {GRID}; }}
.ins-row:last-child {{ border-bottom: none; }}
.ins-k {{ font-weight: 700; font-size: .86rem; color: {NAVY}; }}
.ins-v {{ font-size: .88rem; color: {INK}; line-height: 1.55; }}

/* ---------- Perbandingan rute ---------- */
.cmp-leg {{ display: flex; flex-wrap: wrap; gap: 16px; font-size: .8rem; color: {MUTED}; margin: 0 0 6px 4px; }}
.cmp-leg i {{ display: inline-block; width: 11px; height: 11px; border-radius: 3px; margin-right: 6px; vertical-align: -1px; }}
.cmp-r {{ display: grid; grid-template-columns: 190px 1fr 86px; gap: 14px; align-items: center;
          padding: 9px 4px; border-top: 1px solid {GRID}; }}
.cmp-l {{ font-size: .86rem; color: {INK}; font-weight: 600; }}
.cmp-b {{ display: grid; gap: 5px; }}
.cmp-bar {{ display: flex; align-items: center; gap: 8px; }}
.cmp-fill {{ height: 14px; border-radius: 3px; min-width: 3px; flex: 0 0 auto; }}
.cmp-bar em {{ font-style: normal; font-size: .8rem; color: {INK}; white-space: nowrap; }}
.cmp-x {{ font-size: .82rem; color: {MUTED}; text-align: right; }}
.cmp-x b {{ color: {INK}; font-size: .95rem; }}
@media (max-width: 800px) {{ .cmp-r {{ grid-template-columns: 1fr; gap: 6px; }} .cmp-x {{ text-align: left; }} }}
/* ---------- Filter ---------- */
div[data-testid="stExpander"] {{ border: 1px solid rgba(14,61,126,.12); border-radius: 18px; overflow: hidden;
        background: rgba(255,255,255,.88); box-shadow: 0 6px 20px rgba(14,61,126,.08); }}
div[data-testid="stExpander"] details {{ border: none; }}
div[data-testid="stExpander"] summary {{ background: linear-gradient(95deg, #e4efff 0%, #f4f9ff 55%, #ffffff 100%); padding: 12px 18px; }}
div[data-testid="stExpander"] summary p {{ font-weight: 800; color: {NAVY}; letter-spacing: .02em; }}
div[data-testid="stExpander"] summary p::before {{ content: ""; display: inline-block; width: 18px; height: 18px; margin-right: 9px;
        vertical-align: -3px; background: {NAVY}; -webkit-mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M3 5h18l-7 8v6l-4 2v-8z'/%3E%3C/svg%3E") center / contain no-repeat;
        mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M3 5h18l-7 8v6l-4 2v-8z'/%3E%3C/svg%3E") center / contain no-repeat; }}
div[data-testid="stExpander"] [data-testid="stWidgetLabel"] p {{ font-size: .72rem; font-weight: 800; letter-spacing: .06em;
        text-transform: uppercase; color: {MUTED}; }}
div[data-testid="stExpander"] [data-baseweb="select"] > div,
div[data-testid="stExpander"] [data-testid="stDateInput"] [data-baseweb="input"],
div[data-testid="stExpander"] [data-testid="stDateInput"] [data-baseweb="base-input"] {{ background: #eef4fc; border-radius: 12px;
        border: 1px solid transparent; transition: border-color .15s ease, box-shadow .15s ease; }}
div[data-testid="stExpander"] [data-baseweb="select"] > div:hover,
div[data-testid="stExpander"] [data-testid="stDateInput"] [data-baseweb="input"]:hover {{ border-color: {AQUA}; }}
div[data-testid="stExpander"] [data-baseweb="select"] > div:focus-within,
div[data-testid="stExpander"] [data-testid="stDateInput"] [data-baseweb="input"]:focus-within {{ border-color: {NAVY};
        box-shadow: 0 0 0 3px rgba(14,61,126,.12); }}
div[data-testid="stExpander"] [data-baseweb="tag"] {{ background: {NAVY}; border-radius: 999px; }}
div[data-testid="stExpander"] [data-baseweb="tag"] span {{ color: #ffffff; }}
div[data-testid="stExpander"] [data-baseweb="tag"] svg {{ fill: #ffffff; }}
div[data-testid="stExpander"] [role="radiogroup"] {{ gap: 6px; flex-wrap: nowrap; }}
div[data-testid="stExpander"] [role="radiogroup"] label {{ background: #eef4fc; border-radius: 999px; padding: 4px 12px 4px 8px; white-space: nowrap;
        border: 1px solid transparent; margin-right: 0; }}
div[data-testid="stExpander"] [role="radiogroup"] label:has(input:checked) {{ background: {NAVY}; }}
div[data-testid="stExpander"] [role="radiogroup"] label:has(input:checked) p {{ color: #ffffff; font-weight: 700; }}
div[data-testid="stExpander"] [data-testid="stSlider"] [role="slider"] {{ background: {AQUA}; box-shadow: 0 0 0 4px rgba(0,184,148,.18); }}
[class*="st-key-reset_"] button {{ border-radius: 999px; border: 1px solid rgba(14,61,126,.25); background: #ffffff; color: {NAVY};
        font-weight: 700; padding: 4px 16px; min-height: 0; transition: background .15s ease, color .15s ease; }}
[class*="st-key-reset_"] button:hover {{ background: {NAVY}; color: #ffffff; border-color: {NAVY}; }}
[class*="st-key-reset_"] button:hover p {{ color: #ffffff; }}
[class*="st-key-ffoot_"] [data-testid="stHorizontalBlock"] {{ gap: .6rem; justify-content: flex-start; align-items: center; }}
[class*="st-key-ffoot_"] [data-testid="stColumn"] {{ flex: 0 0 auto !important; width: auto !important; min-width: 0 !important; }}
.fchip {{ display: inline-block; margin-top: 7px; padding: 4px 13px; border-radius: 999px; font-size: .78rem; font-weight: 700;
        background: #eef4fc; color: {MUTED}; }}
.fchip.on {{ background: #fff0e6; color: #a8480f; }}
/* ---------- Halaman pemuatan ---------- */
@keyframes ldFade {{ to {{ opacity: 1; }} }}
@keyframes ldPulse {{ 0%, 100% {{ transform: scale(.92); }} 50% {{ transform: scale(1.07); }} }}
.stApp[data-test-script-state="running"]::before, .stApp[data-test-script-state="initial"]::before {{
    content: ""; position: fixed; inset: 0; z-index: 999990; pointer-events: none; opacity: 0;
    background: rgba(247,250,254,.90); backdrop-filter: blur(3px); animation: ldFade .25s ease .7s forwards; }}
.stApp[data-test-script-state="running"]::after, .stApp[data-test-script-state="initial"]::after {{
    content: ""; position: fixed; left: 50%; top: 50%; width: 120px; height: 120px; margin: -60px 0 0 -60px; z-index: 999991;
    pointer-events: none; opacity: 0; background: url("{_LOADER_URI}") center / contain no-repeat;
    animation: ldFade .25s ease .7s forwards, ldPulse 1.4s ease-in-out .95s infinite; }}
</style>
"""

# ---- Kompatibilitas versi Streamlit ----


def _st_version():
    try:
        return tuple(int(x) for x in st.__version__.split(".")[:2])
    except Exception:
        return (0, 0)


NEW_API = _st_version() >= (1, 50)
PLOT_CONFIG = {"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"]}


def show(fig, key=None):
    if NEW_API:
        st.plotly_chart(fig, width="stretch", config=PLOT_CONFIG, key=key)
    else:
        st.plotly_chart(fig, use_container_width=True, config=PLOT_CONFIG, key=key)


COLUMN_LABELS = {
    # waktu
    "transit_date": "Tanggal", "periode": "Periode", "year_num": "Tahun", "month_num": "Bulan (angka)",
    "month_name": "Bulan", "first_date": "Tanggal pertama", "last_date": "Tanggal terakhir",
    # dimensi transit
    "commodity_clean": "Komoditas", "destination_clean": "Tujuan", "transit_status_group": "Status transit",
    "transit_status": "Status transit", "is_rerouted": "Dialihkan", "rerouted": "Dialihkan", "dialihkan": "Dialihkan",
    "naval_escort_status": "Status pengawalan", "flag": "Bendera kapal", "continent": "Benua",
    "trade_tier": "Tingkat perdagangan",
    # ukuran transit
    "total_transits": "Jumlah transit", "transits": "Jumlah transit",
    "total_transit_cost_usd": "Total biaya transit (USD)", "cost": "Total biaya transit (USD)",
    "avg_transit_cost_usd": "Biaya rata-rata per transit (USD)", "avg_cost": "Biaya rata-rata per transit (USD)",
    "total_reroute_penalty_usd": "Total penalti pengalihan (USD)", "penalty": "Total penalti pengalihan (USD)",
    "avg_penalty": "Penalti rata-rata per transit (USD)",
    "total_extra_fuel_tonnes": "Total BBM ekstra (ton)", "fuel": "Total BBM ekstra (ton)",
    "avg_fuel": "BBM ekstra rata-rata per transit (ton)",
    "delay_days": "Total hari keterlambatan", "avg_days_delayed": "Keterlambatan rata-rata (hari per transit)",
    "avg_delay_days": "Keterlambatan rata-rata (hari per transit)", "avg_delay": "Keterlambatan rata-rata (hari per transit)",
    "total_cargo_value_usd": "Estimasi nilai kargo (USD)", "total_asset_at_risk_usd": "Aset berisiko (USD)",
    "total_toll_usd": "Total tol (USD)", "total_insurance_cost_usd": "Total biaya asuransi (USD)",
    "avg_premium_delta_pct": "Kenaikan premi rata-rata (%)",
    "reroute_share": "Porsi dialihkan (%)",
    # pelabuhan
    "portid": "ID pelabuhan", "portname": "Nama pelabuhan", "country": "Negara", "iso3": "Kode negara",
    "total_portcalls": "Jumlah kunjungan kapal", "tanker_portcalls": "Kunjungan kapal tanker",
    "cargo_portcalls": "Kunjungan kapal kargo", "total_import": "Estimasi impor", "total_export": "Estimasi ekspor",
    "total_trade_volume": "Estimasi volume perdagangan", "is_hormuz_mapped_port": "Terpetakan ke tujuan Hormuz",
    "Layer": "Lapisan",
}
HIDDEN_COLUMNS = ["premium_wsum"]


def friendly(df):
    """Nama kolom Indonesia, tanggal tanpa jam, boolean sebagai Ya/Tidak."""
    d = df.drop(columns=[c for c in HIDDEN_COLUMNS if c in df.columns]).copy()
    used = set(d.columns)
    mapping = {}
    for c in d.columns:
        new = COLUMN_LABELS.get(c)
        if new and new not in used and new not in mapping.values():
            mapping[c] = new
    d = d.rename(columns=mapping)
    for c in d.columns:
        ser = d[c]
        if pd.api.types.is_bool_dtype(ser):
            d[c] = ser.map({True: "Ya", False: "Tidak"})
        elif pd.api.types.is_datetime64_any_dtype(ser):
            has_time = (ser.dropna() != ser.dropna().dt.normalize()).any()
            d[c] = ser.dt.strftime("%d/%m/%Y %H:%M" if has_time else "%d/%m/%Y")
    return d


def table(df, **kw):
    df = friendly(df)
    if NEW_API:
        st.dataframe(df, width="stretch", hide_index=True, **kw)
    else:
        st.dataframe(df, use_container_width=True, hide_index=True, **kw)


def text_table(df):
    """Tabel HTML dengan isi sel yang dibungkus."""
    df = friendly(df).fillna("")
    head = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
    body = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for v in row) + "</tr>"
        for row in df.itertuples(index=False, name=None)
    )
    st.markdown(f'<div class="ttab-w"><table class="ttab"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>',
                unsafe_allow_html=True)


# ---- Format angka ----


def fmt_usd(v):
    if v is None or pd.isna(v):
        return "-"
    a = abs(float(v))
    sign = "-" if v < 0 else ""
    if a >= 1e9:
        return f"{sign}${a / 1e9:,.2f} miliar"
    if a >= 1e6:
        return f"{sign}${a / 1e6:,.1f} juta"
    if a >= 1e3:
        return f"{sign}${a / 1e3:,.1f} rb"
    return f"{sign}${a:,.0f}"


def fmt_compact(v):
    if v is None or pd.isna(v):
        return "-"
    a = abs(float(v))
    sign = "-" if v < 0 else ""
    if a >= 1e9:
        return f"{sign}{a / 1e9:,.2f} miliar"
    if a >= 1e6:
        return f"{sign}{a / 1e6:,.1f} juta"
    if a >= 1e3:
        return f"{sign}{a / 1e3:,.1f} rb"
    return f"{sign}{a:,.0f}"


# ---- Akses data ----


@st.cache_resource
def get_engine():
    user = os.getenv("DB_USER", "postgres")
    password = os.getenv("DB_PASSWORD", "")
    dbname = os.getenv("DB_NAME", "hormuz_dwh")
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "5433")
    return create_engine(
        f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{dbname}",
        pool_pre_ping=True,
        # DB_SSLMODE=require untuk database hosting
        connect_args={"sslmode": os.getenv("DB_SSLMODE", "prefer")},
    )


def read_sql(query, params=None):
    return pd.read_sql(text(query), get_engine(), params=params)


def to_bool(v):
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if v is None or pd.isna(v):
        return False
    return str(v).strip().lower() in {"true", "t", "1", "yes", "y", "ya"}


def num_cols(df, cols, fill=0.0):
    """Ubah kolom ke numerik; kolom yang tidak ada diisi fill."""
    for c in cols:
        if c in df.columns:
            s = pd.to_numeric(df[c], errors="coerce")
            df[c] = s.fillna(fill) if fill is not None else s
        else:
            df[c] = fill if fill is not None else np.nan
    return df


RISK_NUM = [
    "total_transits", "total_transit_cost_usd", "avg_transit_cost_usd", "total_reroute_penalty_usd",
    "total_extra_fuel_tonnes", "total_cargo_value_usd", "total_asset_at_risk_usd", "avg_days_delayed",
    "total_toll_usd", "total_insurance_cost_usd", "avg_premium_delta_pct",
]
DC_NUM = [
    "total_transits", "rerouted_transits", "total_transit_cost_usd",
    "total_reroute_penalty_usd", "total_asset_at_risk_usd",
]
TREND_NUM = [
    "n_total", "n_tanker", "n_cargo", "ma7", "baseline_median", "pre_crisis_baseline_median",
    "pct_of_pre_crisis_baseline", "n_container", "n_dry_bulk", "n_general_cargo", "n_roro",
]
MAP_NUM = ["total_portcalls", "tanker_portcalls", "total_import", "total_export"]
PORT_NUM = [
    "total_portcalls", "cargo_portcalls", "container_portcalls",
    "total_import", "total_export", "total_trade_volume",
]


def prep_risk(df):
    df = df.copy()
    df["transit_date"] = pd.to_datetime(df.get("transit_date"), errors="coerce")
    df = num_cols(df, RISK_NUM)
    df["is_rerouted"] = df["is_rerouted"].map(to_bool) if "is_rerouted" in df.columns else False
    if "transit_status_group" not in df.columns:
        df["transit_status_group"] = "Semua"
    df["delay_days"] = df["avg_days_delayed"] * df["total_transits"]
    df["premium_wsum"] = df["avg_premium_delta_pct"] * df["total_transits"]
    return df


def prep_dc(df):
    df = df.copy()
    df = num_cols(df, DC_NUM)
    for c in ["destination_clean", "commodity_clean", "transit_status_group"]:
        if c not in df.columns:
            df[c] = "Tidak diketahui"
    return df


def prep_trend(df):
    df = df.copy()
    df["transit_date"] = pd.to_datetime(df.get("transit_date"), errors="coerce")
    df = num_cols(df, TREND_NUM, fill=None)
    # Bila kolom persentase kosong, hitung dari n_total / median baseline pra-krisis
    if df["pct_of_pre_crisis_baseline"].isna().all():
        base = df["pre_crisis_baseline_median"]
        if base.isna().all():
            base = df["baseline_median"]
        df["pct_of_pre_crisis_baseline"] = (df["n_total"] / base.where(base > 0) * 100).round(2)
    return df.sort_values("transit_date").reset_index(drop=True)


@st.cache_data(ttl=300, show_spinner="Memuat data mart...")
def load_core():
    risk = prep_risk(read_sql("SELECT * FROM mart.mv_hormuz_daily_risk_summary"))
    dc = prep_dc(read_sql("SELECT * FROM mart.mv_hormuz_destination_commodity_risk"))
    trend = prep_trend(read_sql("SELECT * FROM mart.mv_hormuz_daily_transit_trend"))
    mapped = num_cols(read_sql("SELECT * FROM mart.mv_hormuz_mapped_ports_summary"), MAP_NUM)
    return risk, dc, trend, mapped


@st.cache_data(ttl=300)
def load_stamp():
    """Waktu dashboard terakhir membaca database."""
    return pd.Timestamp.now()


@st.cache_data(ttl=300)
def load_etl_time():
    """Waktu ETL terakhir dari stg.etl_log (None bila belum ada log)."""
    try:
        r = read_sql("SELECT (now()::timestamp - MAX(logged_at)) AS umur FROM stg.etl_log WHERE status = 'OK'")
        umur = r.iloc[0]["umur"]
        if pd.isna(umur):
            return None
        return pd.Timestamp.now() - pd.Timedelta(umur)
    except Exception:
        log.warning("Waktu ETL tidak terbaca dari stg.etl_log", exc_info=True)
        return None


@st.cache_data(ttl=300)
def load_etl_failure():
    """Waktu kegagalan ETL bila ada catatan FAILED yang lebih baru dari catatan OK terakhir; selain itu None."""
    try:
        r = read_sql(
            "SELECT (now()::timestamp - MAX(logged_at)) AS umur FROM stg.etl_log "
            "WHERE status = 'FAILED' AND logged_at > COALESCE((SELECT MAX(logged_at) FROM stg.etl_log WHERE status = 'OK'), TIMESTAMP 'epoch')"
        )
        umur = r.iloc[0]["umur"]
        if pd.isna(umur):
            return None
        return pd.Timestamp.now() - pd.Timedelta(umur)
    except Exception:
        log.warning("Status kegagalan ETL tidak terbaca", exc_info=True)
        return None


def ago_text(ts):
    """Contoh: '3 jam lalu', '2 hari lalu'."""
    sec = max((pd.Timestamp.now() - ts).total_seconds(), 0)
    if sec < 90:
        return "baru saja"
    if sec < 3600:
        return f"{int(sec // 60)} menit lalu"
    if sec < 86400:
        return f"{int(sec // 3600)} jam lalu"
    days, rem = int(sec // 86400), sec % 86400
    hours = int(rem // 3600)
    return f"{days} hari {hours} jam lalu" if hours else f"{days} hari lalu"


@st.cache_data(ttl=300)
def load_risk_detail():
    """None bila mart belum dibuat."""
    try:
        df = prep_risk(read_sql("SELECT * FROM mart.mv_hormuz_risk_detail"))
    except Exception:
        log.warning("mart.mv_hormuz_risk_detail tidak terbaca; memakai mart ringkasan", exc_info=True)
        return None
    needed = {"commodity_clean", "destination_clean"}
    return df if needed.issubset(df.columns) and not df.empty else None


@st.cache_data(ttl=300)
def load_monthly_ports(years):
    if not years:
        return pd.DataFrame()
    df = read_sql(
        "SELECT * FROM mart.mv_port_activity_monthly WHERE year_num = ANY(:ys)",
        params={"ys": [int(y) for y in years]},
    )
    df = num_cols(df, PORT_NUM)
    df["year_num"] = pd.to_numeric(df["year_num"], errors="coerce").astype(int)
    df["month_num"] = pd.to_numeric(df["month_num"], errors="coerce").astype(int)
    if "is_hormuz_mapped_port" in df.columns:
        df["is_hormuz_mapped_port"] = df["is_hormuz_mapped_port"].map(to_bool)
    else:
        df["is_hormuz_mapped_port"] = False
    return df


LAYER_TARGETS = [
    ("stg", "stg_transit_risk_raw", "Staging risiko transit"),
    ("stg", "stg_port_activity_raw", "Staging aktivitas pelabuhan"),
    ("cln", "cln_port_activity", "Cleaned aktivitas pelabuhan"),
    ("cln", "cln_map_destination_port", "Cleaned mapping destinasi"),
    ("dw", "dim_date", "DW dimensi tanggal"),
    ("dw", "dim_port", "DW dimensi pelabuhan"),
    ("dw", "fact_port_activity", "DW fakta aktivitas pelabuhan"),
    ("dw", "dim_escort_status", "DW dimensi status pengawalan"),
    ("dw", "dim_trade_context", "DW dimensi konteks perdagangan"),
    ("mart", "mv_hormuz_daily_risk_summary", "Mart risiko harian Hormuz"),
    ("mart", "mv_hormuz_risk_detail", "Mart detail risiko (+ komoditas & tujuan)"),
    ("mart", "mv_hormuz_destination_commodity_risk", "Mart risiko tujuan & komoditas"),
    ("mart", "mv_hormuz_daily_transit_trend", "Mart tren harian chokepoint"),
    ("mart", "mv_hormuz_mapped_ports_summary", "Mart pelabuhan terpetakan Hormuz"),
    ("mart", "mv_port_activity_monthly", "Mart aktivitas pelabuhan bulanan"),
]


@st.cache_data(ttl=300)
def load_layer_reconciliation():
    rows = []
    with get_engine().connect() as conn:
        for schema_name, rel_name, desc in LAYER_TARGETS:
            exists = conn.execute(
                text(
                    """
                    SELECT EXISTS (
                      SELECT 1 FROM pg_catalog.pg_class c
                      JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
                      WHERE n.nspname = :s AND c.relname = :r AND c.relkind IN ('r','p','v','m')
                    )
                    """
                ),
                {"s": schema_name, "r": rel_name},
            ).scalar()
            cnt = None
            if exists:
                cnt = int(conn.execute(text(f'SELECT COUNT(*) FROM "{schema_name}"."{rel_name}"')).scalar() or 0)
            rows.append(
                {
                    "Layer": schema_name,
                    "Objek": rel_name,
                    "Keterangan": desc,
                    "Jumlah baris": cnt,
                    "Status": "Aktif" if exists else "Tidak ditemukan",
                }
            )
    return pd.DataFrame(rows)


@st.cache_data(ttl=300)
def load_stg_profile():
    """Profil kualitas data staging; None bila tabel tidak ada."""
    q = """
    SELECT COUNT(*) AS total,
      COUNT(*) FILTER (WHERE "date" IS NULL OR "date" = '')                              AS date_kosong,
      COUNT(*) FILTER (WHERE vessel_name IS NULL OR vessel_name = '')                    AS vessel_kosong,
      COUNT(*) FILTER (WHERE total_transit_cost_usd IS NULL OR total_transit_cost_usd = '') AS biaya_kosong,
      COUNT(*) FILTER (WHERE total_transit_cost_usd ~ '^-' OR days_delayed ~ '^-'
                          OR reroute_penalty_usd ~ '^-' OR estimated_cargo_value_usd ~ '^-') AS negatif,
      COUNT(*) FILTER (WHERE lower(trim(destination)) IN ('hidden','hidden/private','global port')) AS tujuan_tidak_jelas,
      SUM(NULLIF(total_transit_cost_usd,'')::numeric)          AS cost,
      SUM(NULLIF(reroute_penalty_usd,'')::numeric)             AS penalty,
      SUM(NULLIF(estimated_cargo_value_usd,'')::numeric)       AS cargo,
      SUM(NULLIF(total_asset_value_at_risk_usd,'')::numeric)   AS asset
    FROM stg.stg_transit_risk_raw
    """
    try:
        row = read_sql(q).iloc[0]
        return {k: (float(row[k]) if pd.notna(row[k]) else 0.0) for k in row.index}
    except Exception:
        log.warning("Profil staging tidak terbaca", exc_info=True)
        return None


@st.cache_data(ttl=300)
def load_rejected_count():
    try:
        return int(read_sql("SELECT COUNT(*) AS n FROM stg.stg_rejected").iloc[0]["n"])
    except Exception:
        log.warning("stg.stg_rejected tidak terbaca", exc_info=True)
        return None


# ---- Logika analitik ----


def is_identified(s):
    ser = s.fillna("unknown").astype(str).str.strip().str.lower()
    return ~ser.isin(UNIDENTIFIED)


def kpis(df):
    tr = float(df["total_transits"].sum())
    cost = float(df["total_transit_cost_usd"].sum())
    delay = float(df["delay_days"].sum())
    rer = float(df.loc[df["is_rerouted"], "total_transits"].sum())
    return {
        "transits": tr,
        "cost": cost,
        "avg_cost": cost / tr if tr else 0.0,
        "delay_days": delay,
        "avg_delay": delay / tr if tr else 0.0,
        "rerouted": rer,
        "reroute_share": rer / tr * 100 if tr else 0.0,
        "cargo": float(df["total_cargo_value_usd"].sum()),
        "asset": float(df["total_asset_at_risk_usd"].sum()),
        "penalty": float(df["total_reroute_penalty_usd"].sum()),
        "fuel": float(df["total_extra_fuel_tonnes"].sum()),
    }


def route_compare(df):
    g = (
        df.groupby("is_rerouted")
        .agg(
            transits=("total_transits", "sum"),
            cost=("total_transit_cost_usd", "sum"),
            penalty=("total_reroute_penalty_usd", "sum"),
            fuel=("total_extra_fuel_tonnes", "sum"),
            delay_days=("delay_days", "sum"),
        )
        .reindex([False, True])
        .fillna(0.0)
    )
    denom = g["transits"].replace(0, np.nan)
    g["avg_cost"] = (g["cost"] / denom).fillna(0.0)
    g["avg_penalty"] = (g["penalty"] / denom).fillna(0.0)
    g["avg_fuel"] = (g["fuel"] / denom).fillna(0.0)
    g["avg_delay_days"] = (g["delay_days"] / denom).fillna(0.0)
    return g


def to_period_start(s, gran):
    s = pd.to_datetime(s)
    if gran == "Bulanan":
        return s.dt.to_period("M").dt.start_time
    if gran == "Mingguan":
        return s.dt.to_period("W").dt.start_time
    return s.dt.normalize()


def default_granularity(df):
    if df.empty or df["transit_date"].isna().all():
        return "Harian"
    span = (df["transit_date"].max() - df["transit_date"].min()).days
    return "Harian" if span <= 75 else ("Mingguan" if span <= 240 else "Bulanan")


def period_series(df, gran, cols):
    d = df.copy()
    d["periode"] = to_period_start(d["transit_date"], gran)
    return d.groupby("periode", as_index=False)[cols].sum().sort_values("periode")


def by_dim(df, dim):
    cols = [c for c in ["total_transits", "total_transit_cost_usd", "total_reroute_penalty_usd",
                        "total_asset_at_risk_usd"] if c in df.columns]
    return df.groupby(dim, as_index=False)[cols].sum().sort_values("total_transit_cost_usd", ascending=False)


def delay_by_status(df):
    g = df.groupby("transit_status_group", as_index=False).agg(
        transits=("total_transits", "sum"), delay_days=("delay_days", "sum")
    )
    g["avg_delay"] = g["delay_days"] / g["transits"].replace(0, np.nan)
    return g.fillna({"avg_delay": 0.0}).sort_values("avg_delay", ascending=False)


def delay_insights(d):
    """Temuan keterlambatan per status."""
    tot_tr = float(d["transits"].sum())
    total_delay = float(d["delay_days"].sum())
    pos = d[d["avg_delay"] > 0]
    zero = d[d["avg_delay"] <= 0]
    if tot_tr <= 0:
        return None
    if pos.empty:
        return [("Apa yang terjadi", "Tidak ada hari keterlambatan tercatat pada filter ini."),
                ("Rekomendasi", "Longgarkan filter atau periksa kolom days_delayed pada sumber.")]
    names_pos = ", ".join(pos["transit_status_group"].astype(str))
    names_zero = ", ".join(zero["transit_status_group"].astype(str)) or "status lain"
    share = float(pos["transits"].sum()) / tot_tr * 100
    vals = pos["avg_delay"].round(2).unique()
    constant = len(vals) == 1
    avg_txt = f"{vals[0]:,.0f} hari" if constant else f"{pos['avg_delay'].min():,.1f} sampai {pos['avg_delay'].max():,.1f} hari"
    return [
        ("Apa yang terjadi",
         f"Hanya status {names_pos} ({share:.1f}% transit) yang mencatat keterlambatan, yaitu {avg_txt} per transit. "
         f"Status {names_zero} tercatat 0 hari."),
        ("Mengapa terjadi",
         ("Nilainya identik pada semua transit terdampak dan 0 pada lainnya, juga di tabel staging, sehingga tidak "
          "ada variasi yang bisa dijelaskan." if constant else
          "Keterlambatan hanya terisi pada status terdampak; penyebabnya tidak dapat disimpulkan dari data.")),
        ("Apa dampaknya",
         f"Seluruh {total_delay:,.0f} hari keterlambatan berasal dari status {names_pos}. Variasi keterlambatan antar "
         "kapal tidak dapat dianalisis dari data ini."),
        ("Rekomendasi",
         "Pakai angka ini sebagai asumsi tetap saat menghitung dampak pengalihan rute. Untuk analisis keterlambatan "
         "yang sebenarnya, minta data waktu tiba aktual dari sumber operasional."),
    ]


def risk_insights(g):
    yes, no = g.loc[True], g.loc[False]
    if yes["transits"] <= 0 or no["transits"] <= 0:
        return [("Catatan", "Pembanding dialihkan vs tidak dialihkan belum lengkap pada filter ini. "
                            "Longgarkan filter status atau pengalihan rute.")]
    share_t = yes["transits"] / (yes["transits"] + no["transits"]) * 100
    share_c = yes["cost"] / (yes["cost"] + no["cost"]) * 100
    ratio = yes["avg_cost"] / no["avg_cost"] if no["avg_cost"] > 0 else float("nan")
    premium = yes["avg_cost"] - no["avg_cost"]
    ratio_txt = f", sekitar {ratio:.1f}x lipat." if ratio == ratio else "."
    return [
        ("Apa yang terjadi",
         f"Transit dialihkan adalah {share_t:.1f}% dari jumlah transit tetapi {share_c:.1f}% dari total biaya. "
         f"Rata-rata biaya per transit {fmt_usd(yes['avg_cost'])} (dialihkan) vs {fmt_usd(no['avg_cost'])} "
         f"(tidak dialihkan){ratio_txt}"),
        ("Mengapa terjadi",
         f"Pada data, transit dialihkan mencatat penalti rute rata-rata {fmt_usd(yes['avg_penalty'])} per transit, "
         f"bahan bakar ekstra {yes['avg_fuel']:,.1f} ton (vs {no['avg_fuel']:,.1f} ton) dan keterlambatan "
         f"{yes['avg_delay_days']:,.1f} hari (vs {no['avg_delay_days']:,.1f} hari). Perbedaan ini menggambarkan data, "
         f"bukan penyebab."),
        ("Apa dampaknya",
         (f"Premi biaya rata-rata per transit dialihkan sekitar {fmt_usd(premium)}; total premi pada filter ini "
          f"sekitar {fmt_usd(premium * yes['transits'])}. "
          if premium >= 0 else
          f"Biaya rata-rata per transit dialihkan justru lebih rendah sekitar {fmt_usd(-premium)} dibanding "
          f"yang tidak dialihkan pada filter ini. ")
         + "Penalti dilaporkan terpisah dari biaya transit agar tidak terhitung ganda."),
        ("Rekomendasi",
         "Komersial & Charter: jadikan premi ini dasar tarif tambahan dan negosiasi rute alternatif. "
         "Operasi: tinjau kapal dengan keterlambatan di atas rata-rata. Manajemen risiko: prioritaskan "
         "komoditas dengan aset berisiko terbesar (halaman 02)."),
    ]


def exposure_insights(f_dc):
    comm = by_dim(f_dc, "commodity_clean").sort_values("total_asset_at_risk_usd", ascending=False)
    total_asset = float(f_dc["total_asset_at_risk_usd"].sum())
    if comm.empty or total_asset <= 0:
        return None
    top = comm.iloc[0]
    share1 = top["total_asset_at_risk_usd"] / total_asset * 100
    second = ""
    if len(comm) > 1:
        s2 = comm.iloc[1]
        second = f", disusul {s2['commodity_clean']} ({s2['total_asset_at_risk_usd'] / total_asset * 100:.1f}%)"
    unid_mask = ~is_identified(f_dc["destination_clean"])
    unid_asset = float(f_dc.loc[unid_mask, "total_asset_at_risk_usd"].sum()) / total_asset * 100
    return [
        ("Apa yang terjadi",
         f"Komoditas dengan aset berisiko terbesar adalah {top['commodity_clean']} "
         f"({fmt_usd(top['total_asset_at_risk_usd'])}, {share1:.1f}% dari total){second}."),
        ("Mengapa terjadi",
         f"{top['commodity_clean']} mencakup {top['total_transits'] / float(f_dc['total_transits'].sum()) * 100:.1f}% "
         f"transit dan {share1:.1f}% aset berisiko pada filter ini."),
        ("Apa dampaknya",
         f"{unid_asset:.1f}% aset berisiko tercatat pada tujuan tidak teridentifikasi (Hidden/Global Port), "
         f"sehingga peringkat pelabuhan hanya mewakili {100 - unid_asset:.1f}% eksposur."),
        ("Rekomendasi",
         "Manajemen risiko: prioritaskan pengamanan dan tinjauan asuransi pada komoditas teratas. "
         "Komersial: minta kejelasan tujuan akhir pada klien agar eksposur per pelabuhan dapat dihitung utuh."),
    ]


def low_periods(t, thr):
    """Periode berturut-turut saat MA-7 di bawah ambang; mengembalikan (tabel, persen terendah, tanggal terendah)."""
    if "ma7" not in t.columns or "pre_crisis_baseline_median" not in t.columns:
        return pd.DataFrame(), None, None
    d = t[["transit_date", "ma7", "pre_crisis_baseline_median"]].dropna().sort_values("transit_date").copy()
    d = d[d["pre_crisis_baseline_median"] > 0]
    if d.empty:
        return pd.DataFrame(), None, None
    d["pct7"] = d["ma7"] / d["pre_crisis_baseline_median"] * 100
    low = d.loc[d["pct7"].idxmin()]
    below = d["pct7"] < thr
    gap = (d["transit_date"].diff().dt.days.fillna(1) > 1)
    d["grp"] = ((below != below.shift()) | gap).cumsum()
    rows = []
    for _, g in d[below].groupby("grp"):
        rows.append({
            "Mulai": g["transit_date"].min(), "Selesai": g["transit_date"].max(), "Lama (hari)": len(g),
            "MA-7 terendah (% baseline)": round(float(g["pct7"].min()), 1),
            "Rata-rata MA-7 (% baseline)": round(float(g["pct7"].mean()), 1),
        })
    out = pd.DataFrame(rows)
    if not out.empty:
        out = out.sort_values(["Lama (hari)", "MA-7 terendah (% baseline)"], ascending=[False, True]).head(5)
        out["Mulai"] = out["Mulai"].dt.strftime("%d/%m/%Y")
        out["Selesai"] = out["Selesai"].dt.strftime("%d/%m/%Y")
    return out.reset_index(drop=True), float(low["pct7"]), low["transit_date"]


def trend_display(t):
    """Tabel tren untuk ditampilkan: tanpa kolom teknis dan kolom kosong."""
    d = t.copy()
    d["Tanggal"] = d["transit_date"].dt.strftime("%d/%m/%Y")
    if "is_weekend" in d.columns:
        wk = d["is_weekend"].map({True: "Akhir pekan", False: "Hari kerja"})
        d["Hari"] = wk.fillna("-")
    names = {"n_total": "Total kapal", "n_tanker": "Tanker", "n_cargo": "Kargo",
             "n_container": "Kontainer", "n_dry_bulk": "Curah kering", "n_general_cargo": "Kargo umum",
             "n_roro": "Ro-Ro", "ma7": "MA-7", "pre_crisis_baseline_median": "Baseline pra-krisis",
             "pct_of_pre_crisis_baseline": "% baseline pra-krisis"}
    keep = ["Tanggal", "Hari"] + [c for c in names if c in d.columns]
    d = d[[c for c in keep if c in d.columns]].rename(columns=names)
    return d.dropna(axis=1, how="all")


def traffic_insights(f_trend):
    t = f_trend.dropna(subset=["n_total"]).sort_values("transit_date").copy()
    if len(t) < 2:
        return None
    t["prev"] = t["n_total"].shift(1)
    t["chg"] = np.where(t["prev"] > 0, (t["n_total"] - t["prev"]) / t["prev"] * 100, np.nan)
    worst = t.loc[t["chg"].idxmin()] if t["chg"].notna().any() else None
    last = t.iloc[-1]
    pct = last.get("pct_of_pre_crisis_baseline")
    rows = []
    if pct is not None and pd.notna(pct):
        rows.append(("Apa yang terjadi",
                     f"Pada {last['transit_date']:%d/%m/%Y} lalu lintas berada di {pct:.1f}% dari baseline pra-krisis "
                     f"(rata-rata {t['n_total'].mean():.1f} kapal/hari pada periode terpilih)."))
    else:
        rows.append(("Apa yang terjadi",
                     f"Rata-rata {t['n_total'].mean():.1f} kapal/hari pada periode terpilih."))
    _, low_pct, low_day = low_periods(t, 50)
    if low_pct is not None:
        rows.append(("Titik terendah",
                     f"MA-7 paling rendah pada {low_day:%d/%m/%Y}: {low_pct:.1f}% dari baseline pra-krisis."))
    rows.append(("Mengapa terjadi",
                 "Tidak dapat disimpulkan dari mart ini. Periksa laporan insiden (/api/incidents) pada tanggal "
                 "tersebut; kesamaan waktu bukan bukti sebab-akibat."))
    rows.append(("Rekomendasi",
                 "Operasi: tetapkan ambang peringatan (misalnya MA-7 di bawah 50% baseline) dan tinjau jadwal "
                 "keberangkatan saat ambang terlampaui. Risiko: dokumentasikan hari anomali untuk ditelaah."))
    return rows


# ---- Komponen UI ----


def has_ext(df):
    """True bila mart detail memuat komponen biaya, pengawalan, bendera, dan benua."""
    return df is not None and {"naval_escort_status", "total_toll_usd", "flag", "continent"}.issubset(df.columns)


def cost_components(df):
    """Komposisi total biaya: (total, daftar komponen, tumpang_tindih)."""
    tot = float(df["total_transit_cost_usd"].sum())
    toll = float(df["total_toll_usd"].sum())
    ins = float(df["total_insurance_cost_usd"].sum())
    pen = float(df["total_reroute_penalty_usd"].sum())
    rest = tot - toll - ins - pen
    items = [("Tol", toll), ("Asuransi", ins), ("Penalti pengalihan", pen)]
    overlap = rest < -0.01 * tot if tot else False
    if not overlap:
        items.append(("Lainnya", max(rest, 0.0)))
    return tot, items, overlap


def escort_table(df):
    d = df.assign(rer=np.where(df["is_rerouted"], df["total_transits"], 0.0))
    g = d.groupby("naval_escort_status", as_index=False).agg(
        transits=("total_transits", "sum"), rerouted=("rer", "sum"),
        cost=("total_transit_cost_usd", "sum"), delay_days=("delay_days", "sum"))
    g["reroute_share"] = g["rerouted"] / g["transits"].replace(0, np.nan) * 100
    g["avg_cost"] = g["cost"] / g["transits"].replace(0, np.nan)
    g["avg_delay"] = g["delay_days"] / g["transits"].replace(0, np.nan)
    return g.sort_values("transits", ascending=False).reset_index(drop=True)


def escort_insights(g):
    g = g.dropna(subset=["avg_cost"])
    if len(g) < 2:
        return None
    hi = g.loc[g["avg_cost"].idxmax()]
    lo = g.loc[g["avg_cost"].idxmin()]
    return [
        ("Apa yang terjadi",
         f"Di antara kapal yang lolos, biaya rata-rata per transit tertinggi pada '{hi['naval_escort_status']}' "
         f"({fmt_usd(hi['avg_cost'])}, {hi['transits']:,.0f} transit) dan terendah pada '{lo['naval_escort_status']}' "
         f"({fmt_usd(lo['avg_cost'])}, {lo['transits']:,.0f} transit)."),
        ("Mengapa terjadi",
         "Tidak dapat disimpulkan dari data ini. Kelompok berbeda ukuran dan data berasal dari skenario simulasi, "
         "jadi perbedaan menggambarkan data dan tidak membuktikan efek pengawalan."),
        ("Rekomendasi",
         "Pakai sebagai bahan diskusi kebijakan pengawalan. Uji dengan data operasional nyata sebelum dijadikan dasar keputusan."),
    ]


def previous_range(drange):
    """Rentang dengan panjang sama tepat sebelum rentang terpilih."""
    lo, hi = drange
    days = (hi - lo).days + 1
    return (lo - timedelta(days=days), lo - timedelta(days=1))


def delta_pct(cur, prev):
    if prev is None or prev <= 0:
        return ""
    chg = (cur - prev) / prev * 100
    arrow = "\u25B2" if chg > 0.05 else ("\u25BC" if chg < -0.05 else "=")
    return f"{arrow} {abs(chg):.1f}% vs periode sebelumnya"


def delta_pp(cur, prev):
    if prev is None:
        return ""
    d = cur - prev
    arrow = "\u25B2" if d > 0.05 else ("\u25BC" if d < -0.05 else "=")
    return f"{arrow} {abs(d):.1f} poin vs periode sebelumnya"


def weekly_overlap(df_risk, df_trend):
    """Data risiko dan lalu lintas per minggu pada periode yang beririsan."""
    r = df_risk.dropna(subset=["transit_date"])
    t = df_trend.dropna(subset=["transit_date", "n_total"])
    if r.empty or t.empty:
        return None
    lo = max(r["transit_date"].min(), t["transit_date"].min())
    hi = min(r["transit_date"].max(), t["transit_date"].max())
    if lo > hi:
        return None
    r = r[(r["transit_date"] >= lo) & (r["transit_date"] <= hi)].copy()
    t = t[(t["transit_date"] >= lo) & (t["transit_date"] <= hi)].copy()
    r["minggu"] = to_period_start(r["transit_date"], "Mingguan")
    t["minggu"] = to_period_start(t["transit_date"], "Mingguan")
    r["rer"] = np.where(r["is_rerouted"], r["total_transits"], 0.0)
    rw = r.groupby("minggu", as_index=False).agg(
        transits=("total_transits", "sum"), rer=("rer", "sum"), cost=("total_transit_cost_usd", "sum"))
    rw["reroute_pct"] = rw["rer"] / rw["transits"].replace(0, np.nan) * 100
    tw = t.groupby("minggu", as_index=False).agg(kapal=("n_total", "mean"), baseline=("pre_crisis_baseline_median", "mean"))
    w = tw.merge(rw, on="minggu", how="inner").sort_values("minggu").reset_index(drop=True)
    if w.empty:
        return None
    return w, lo, hi


def overlap_insights(w, lo, hi):
    n = len(w)
    rows = [("Apa yang terlihat",
             f"Pada {lo:%d/%m/%Y} sampai {hi:%d/%m/%Y} ({n} minggu), rata-rata {w['kapal'].mean():.1f} kapal per hari, "
             f"porsi transit dialihkan rata-rata {w['reroute_pct'].mean():.1f}% dan total biaya transit {fmt_usd(w['cost'].sum())}.")]
    if n >= 6 and w["kapal"].std() > 0 and w["reroute_pct"].std() > 0:
        c = float(w["kapal"].corr(w["reroute_pct"]))
        arah = "berlawanan arah" if c < -0.3 else ("searah" if c > 0.3 else "tanpa hubungan yang jelas")
        rows.append(("Hubungan",
                     f"Korelasi mingguan antara kapal per hari dan porsi dialihkan {c:.2f} ({n} minggu): {arah}. "
                     "Titik sedikit dan data risiko simulasi, jadi ini bukan bukti sebab-akibat."))
    else:
        rows.append(("Hubungan", "Titik mingguan terlalu sedikit atau tidak bervariasi untuk menghitung korelasi."))
    rows.append(("Rekomendasi",
                 "Tandai minggu ketika lalu lintas turun dan pengalihan naik bersamaan, lalu telaah minggu itu di halaman 01 "
                 "dan laporan insiden. Jangan dipakai sebagai prediksi."))
    return rows


def freshness_row(name, series):
    d = pd.to_datetime(series).dropna().dt.normalize().drop_duplicates()
    if d.empty:
        return {"Sumber": name, "Tanggal awal": "-", "Tanggal akhir": "-", "Hari terisi": 0, "Rentang (hari)": 0,
                "Kelengkapan": "-"}
    span = int((d.max() - d.min()).days) + 1
    return {"Sumber": name, "Tanggal awal": d.min().strftime("%d/%m/%Y"), "Tanggal akhir": d.max().strftime("%d/%m/%Y"),
            "Hari terisi": int(len(d)), "Rentang (hari)": span, "Kelengkapan": f"{len(d) / span * 100:.1f}%"}


def section(title, desc=""):
    st.markdown(f'<div class="sec"><h2>{html.escape(title)}</h2><p>{html.escape(desc)}</p></div>',
                unsafe_allow_html=True)


KPI_HELP = {
    "Total biaya transit": "Jumlah total biaya seluruh transit pada filter aktif, sesuai kolom total_transit_cost_usd di sumber (data skenario simulasi).",
    "Rata-rata biaya per transit": "Total biaya transit dibagi jumlah transit. Dipakai untuk membandingkan periode atau kelompok yang jumlah transitnya berbeda.",
    "Transit dialihkan": "Jumlah transit yang rutenya dialihkan (status Rerouted). Persentase = transit dialihkan dibagi seluruh transit pada filter aktif.",
    "Total aset berisiko": "Jumlah nilai lambung kapal dan nilai kargo pada transit yang dipilih (total_asset_value_at_risk_usd). Ini nilai paparan skenario, bukan kerugian yang terjadi.",
    "Komoditas teratas": "Komoditas dengan aset berisiko terbesar pada filter aktif. Persentase = porsinya terhadap total aset berisiko.",
    "Aset pada tujuan tidak teridentifikasi": "Porsi aset berisiko pada transit yang tujuannya Hidden, Global Port, atau tidak jelas, sehingga tidak bisa dipetakan ke pelabuhan tertentu.",
    "Port calls (terpetakan)": "Jumlah kunjungan kapal pada pelabuhan yang terpetakan ke tujuan transit Hormuz. Data baseline historis, berakhir 27/10/2024.",
    "Estimasi import (AIS)": "Estimasi volume impor pelabuhan terpetakan dari data AIS. Bukan data bea cukai resmi.",
    "Estimasi export (AIS)": "Estimasi volume ekspor pelabuhan terpetakan dari data AIS. Bukan data bea cukai resmi.",
    "Total port calls": "Jumlah kunjungan kapal semua jenis pada pelabuhan dan periode yang dipilih.",
    "Cargo calls": "Jumlah kunjungan kapal kargo (kontainer, curah kering, kargo umum, Ro-Ro) pada pelabuhan dan periode yang dipilih.",
    "Estimasi volume perdagangan": "Estimasi impor ditambah ekspor dari data AIS pada pelabuhan dan periode yang dipilih. Bukan data bea cukai.",
    "Rata-rata kapal per hari": "Rata-rata jumlah kapal yang melintasi Selat Hormuz per hari pada rentang tanggal yang dipilih (data API).",
    "% baseline pra-krisis": "Jumlah kapal pada hari terakhir dibagi median jumlah kapal harian sebelum 1 Maret 2026, dikali 100. Di bawah 100% berarti lebih sepi dari kondisi normal.",
    "MA-7 terendah": "Nilai terendah rata-rata bergerak 7 hari, dinyatakan sebagai persen dari baseline pra-krisis. Menunjukkan titik paling sepi, bukan satu hari yang kebetulan kosong.",
    "Objek terverifikasi": "Jumlah tabel dan materialized view yang ada dan terbaca di database dibanding daftar objek yang diharapkan pada lapisan stg, cln, dw, dan mart.",
    "Baris sumber (stg transit)": "Jumlah baris di tabel staging stg_transit_risk_raw, yaitu data mentah dari CSV sebelum dibersihkan.",
    "Baris ditolak (stg_rejected)": "Jumlah baris yang gagal validasi saat ETL dan dipindahkan ke stg_rejected. Angka 0 berarti tidak ada yang ditolak.",
}


KPI_ICONS = {
    "": "<path d='M12 3v18M16.5 7.5c0-1.7-2-3-4.5-3S7.5 5.8 7.5 7.5 9.5 10.2 12 10.8s4.5 1.5 4.5 3.2-2 3-4.5 3-4.5-1.3-4.5-3'/>",
    "warm": "<path d='M4 6h9a4 4 0 0 1 0 8H8a3 3 0 0 0 0 6h12M17 17l3 3-3 3' transform='translate(0 -2)'/>",
    "cool": "<path d='M5 20V11M12 20V4M19 20v-6'/>",
    "good": "<path d='M5 12.5l4.5 4.5L19 7.5'/>",
}


KPI_LABEL_ICONS = {
    "Total biaya transit": "<path d='M12 3v18M16.5 7.5c0-1.7-2-3-4.5-3S7.5 5.8 7.5 7.5 9.5 10.2 12 10.8s4.5 1.5 4.5 3.2-2 3-4.5 3-4.5-1.3-4.5-3'/>",
    "Rata-rata biaya per transit": "<path d='M5 20V11M12 20V4M19 20v-6'/>",
    "Transit dialihkan": "<path d='M4 6h9a4 4 0 0 1 0 8H8a3 3 0 0 0 0 6h12M17 17l3 3-3 3' transform='translate(0 -2)'/>",
    "Penalti pengalihan rute": "<path d='M12 3l10 18H2z M12 10v5 M12 18v.5'/>",
    "Total aset berisiko": "<path d='M12 3l8 3v6c0 4.5-3.2 7.8-8 9-4.8-1.2-8-4.5-8-9V6z'/>",
    "Komoditas teratas": "<path d='M3 7l9-4 9 4v10l-9 4-9-4z M3 7l9 4 9-4 M12 11v10'/>",
    "Aset pada tujuan tidak teridentifikasi": "<path d='M12 21s-7-6-7-11a7 7 0 0 1 14 0c0 5-7 11-7 11z M12 7v4 M12 13.5v.5'/>",
    "Port calls (terpetakan)": "<path d='M12 6v14 M7 10h10 M5 15a7 7 0 0 0 14 0 M12 4.2a1.2 1.2 0 1 0 .01 0'/>",
    "Total port calls": "<path d='M12 6v14 M7 10h10 M5 15a7 7 0 0 0 14 0 M12 4.2a1.2 1.2 0 1 0 .01 0'/>",
    "Cargo calls": "<path d='M3 7l9-4 9 4v10l-9 4-9-4z M3 7l9 4 9-4 M12 11v10'/>",
    "Estimasi import (AIS)": "<path d='M12 4v11 M7 11l5 5 5-5 M5 20h14'/>",
    "Estimasi export (AIS)": "<path d='M12 20V9 M7 13l5-5 5 5 M5 4h14'/>",
    "Estimasi volume perdagangan": "<path d='M5 20V11M12 20V4M19 20v-6'/>",
    "Rata-rata kapal per hari": "<path d='M3 17l2 4h14l2-4z M5 17V11h9v6 M14 14h4l3 3 M9 11V7h3v4'/>",
    "% baseline pra-krisis": "<path d='M4 18a8 8 0 0 1 16 0 M12 18l4-6'/>",
    "MA-7 terendah": "<path d='M3 7l6 6 4-4 8 8 M15 17h6v-6'/>",
    "Objek terverifikasi": "<path d='M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3z M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6 M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3'/>",
    "Baris sumber (stg transit)": "<path d='M4 5h16v14H4z M4 10h16 M4 15h16 M10 5v14'/>",
    "Baris ditolak (stg_rejected)": "<path d='M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M9 9l6 6 M15 9l-6 6'/>",
}


def kpi(col, label, value, sub="", tone=""):
    icon = (f'<span class="ico"><svg viewBox="0 0 24 24">'
            f'{KPI_LABEL_ICONS.get(label, KPI_ICONS.get(tone, KPI_ICONS[""]))}</svg></span>')
    col.markdown(
        f'<div class="kpi {tone}">{icon}<div class="lbl">{html.escape(label)}</div>'
        f'<div class="val">{html.escape(str(value))}</div><div class="sub">{html.escape(sub)}</div></div>',
        unsafe_allow_html=True,
    )


def hero(label, value, pill, detail, question, accent, answer, chips):
    """Kartu pembuka halaman. chips: daftar (teks, peringatan)."""
    chip_html = "".join(f'<span class="{"w" if warn else ""}">{html.escape(t)}</span>' for t, warn in chips)
    import re
    q = html.escape(question).replace(html.escape(accent), f"<em>{html.escape(accent)}</em>", 1) if accent else html.escape(question)
    ans = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(answer))
    st.markdown(html_block(f"""
        <div class="hero">
          <div class="hero-k"><div class="hl">{html.escape(label)}</div><div class="hv">{html.escape(value)}</div>
            <div class="hp">{html.escape(pill)}</div><div class="hd">{html.escape(detail)}</div></div>
          <div class="hero-t"><div class="q">{q}</div><div class="a">{ans}</div>
            <div class="c">{chip_html}</div></div>
        </div>"""), unsafe_allow_html=True)


def kpi_row(items):
    """items: daftar (label, nilai, keterangan, tone); maksimal 4 per baris."""
    cols = st.columns(len(items))
    for col, (label, value, sub, tone) in zip(cols, items):
        kpi(col, label, value, sub, tone)


def strip(items):
    """Satu baris chip: daftar (label, nilai)."""
    chips = "".join(f'<span class="chip">{html.escape(k)}: <b>{html.escape(str(v))}</b></span>' for k, v in items)
    st.markdown(f'<div class="strip">{chips}</div>', unsafe_allow_html=True)


# Keterangan di bawah judul panel
PANEL_NOTES = {
    "r1": "Menampilkan total biaya transit per periode. Cara baca: garis naik = biaya membesar; garis putus-putus = rata-rata seluruh periode.",
    "r2": "Membandingkan rata-rata biaya per transit antara kapal dialihkan dan tidak dialihkan. Cara baca: bandingkan dua nilai dalam satu baris; tiap baris punya skala sendiri.",
    "r3": "Jumlah transit menurut status. Cara baca: tinggi batang = jumlah transit; label batang = rata-rata hari terlambat. Catatan: keterlambatan kapal dialihkan konstan 12 hari pada data sumber.",
    "r4": "Biaya total dan penalti reroute per komoditas. Cara baca: batang lebih panjang = beban biaya lebih besar (USD juta).",
    "r5": "Penalti reroute atau bahan bakar tambahan menurut waktu. Cara baca: ganti tab untuk mengubah ukuran; puncak = periode dengan banyak kapal dialihkan.",
    "r6": "Komponen pembentuk total biaya transit (mis. tol, asuransi, penalti reroute). Cara baca: bagian terbesar = komponen yang paling menentukan biaya.",
    "r7": "Membandingkan biaya dan keterlambatan menurut jenis pengawalan. Cara baca: bandingkan antarjenis pengawalan. Catatan: hanya kapal berstatus Passed; kapal dialihkan atau diblokir tidak punya data pengawalan.",
    "e1": "Nilai aset yang berisiko per komoditas. Cara baca: batang lebih panjang = aset terpapar lebih besar (USD juta).",
    "e2": "Nilai aset berisiko per pelabuhan tujuan. Cara baca: sama seperti panel sebelumnya. Catatan: tujuan yang tidak teridentifikasi tidak ikut dihitung.",
    "e3": "Aset berisiko pada tiap pasangan komoditas dan tujuan. Cara baca: lihat keterangan di tiap tab. Catatan: tujuan Hidden dan Global Port ditampilkan apa adanya.",
    "e4": "Aset berisiko menurut bendera kapal atau benua. Cara baca: label batang = USD juta (persen dari total). Catatan: mengikuti filter di atas.",
    "p1": "Pelabuhan di dataset yang berhasil dipetakan ke tujuan Hormuz. Cara baca: tab Import vs export membandingkan volume dagang; tab Port calls menunjukkan jumlah kunjungan kapal.",
    "p2": "Pola aktivitas pelabuhan per bulan. Cara baca: tab pertama membandingkan musim antar tahun; tab kedua melihat tren import dan export. Catatan: 2024 hanya sampai 27 Oktober, jadi Okt-Des tidak sebanding.",
    "p3": "10 pelabuhan dengan estimasi import + export (AIS) terbesar. Cara baca: biru = terpetakan ke tujuan Hormuz; abu-abu = pelabuhan konteks.",
    "t1": "Jumlah kapal per hari terhadap rata-rata 7 hari dan baseline pra-krisis. Cara baca: garis di bawah baseline = lebih sepi dari normal; kembali ke baseline = pulih.",
    "t2": "Lalu lintas dan biaya atau pengalihan pada periode yang beririsan, per minggu. Cara baca: tiga grafik berbagi sumbu waktu, jadi baca ke bawah pada minggu yang sama.",
    "t3": "Sudut pandang tambahan atas lalu lintas. Cara baca: lihat keterangan di tiap tab.",
    "t4": "Rentang hari berturut-turut saat rata-rata 7 hari di bawah {thr}% baseline. Cara baca: tiap baris = satu periode gangguan; makin tinggi ambang (diatur di filter), makin banyak periode yang muncul.",
}


def _note_html(sub):
    t = html.escape(sub)
    for lab in ("Cara baca:", "Catatan:"):
        t = t.replace(lab, f"<b>{lab}</b>")
    return t


def panel(n, title, sub="", sim=False):
    box = st.container(border=True)
    chip = '<span class="sim">Simulasi</span>' if sim else ""
    with box:
        st.markdown(
            f'<div class="ph"><span class="pn">{n}</span><span class="pt">{html.escape(title)}</span>{chip}</div>'
            f'<div class="ps">{_note_html(sub)}</div>',
            unsafe_allow_html=True,
        )
    return box


def insight_card(title, rows):
    section(title)
    if not rows:
        st.info("Belum ada cukup data untuk menyusun temuan pada filter ini.")
        return
    body = "".join(
        f'<div class="ins-row"><div class="ins-k">{html.escape(k)}</div><div class="ins-v">{html.escape(v)}</div></div>'
        for k, v in rows
    )
    st.markdown(f'<div class="ins">{body}</div>', unsafe_allow_html=True)


def table_view(df, fname, label="Lihat tabel data"):
    with st.expander(label):
        table(df)
        st.download_button(
            "Unduh CSV",
            data=friendly(df).to_csv(index=False).encode("utf-8"),
            file_name=fname,
            mime="text/csv",
            key=f"dl_{fname}",
        )


def dictionary(rows):
    with st.expander("Kamus indikator & sumber mart"):
        text_table(pd.DataFrame(rows))


def legend_chips(items):
    """Legenda warna: daftar (warna, teks)."""
    spans = "".join(f'<span><i style="background:{c}"></i>{html.escape(t)}</span>' for c, t in items)
    st.markdown(f'<div class="cmp-leg">{spans}</div>', unsafe_allow_html=True)


def compare_rows(g):
    """Perbandingan dialihkan vs tidak dialihkan sebagai batang HTML."""
    metrics = [
        ("Biaya per transit", "avg_cost", lambda v: fmt_usd(v)),
        ("Penalti reroute per transit", "avg_penalty", lambda v: fmt_usd(v)),
        ("Keterlambatan per transit", "avg_delay_days", lambda v: f"{v:,.2f} hari"),
        ("Bahan bakar ekstra per transit", "avg_fuel", lambda v: f"{v:,.2f} ton"),
    ]
    out = [
        f'<div class="cmp-leg"><span><i style="background:{BLUE}"></i>Tidak dialihkan</span>'
        f'<span><i style="background:{ORANGE}"></i>Dialihkan</span></div>'
    ]
    for label, col, fmt in metrics:
        no, yes = float(g.loc[False, col]), float(g.loc[True, col])
        top = max(no, yes, 1e-12)
        ratio = f"<b>{yes / no:.1f}x</b><br>lipat" if no > 0 and yes > 0 else "<b>-</b>"
        bars = ""
        for val, color in ((no, BLUE), (yes, ORANGE)):
            w = max(val / top * 70, 0.8)
            bars += (f'<div class="cmp-bar"><span class="cmp-fill" style="width:{w:.1f}%;background:{color}"></span>'
                     f'<em>{html.escape(fmt(val))}</em></div>')
        out.append(f'<div class="cmp-r"><div class="cmp-l">{html.escape(label)}</div>'
                   f'<div class="cmp-b">{bars}</div><div class="cmp-x">{ratio}</div></div>')
    st.markdown("".join(out), unsafe_allow_html=True)


def date_bounds(series):
    s = series.dropna()
    return (s.min().date(), s.max().date()) if len(s) else (None, None)


def fk(tag, name):
    """Kunci widget filter; berubah saat filter diatur ulang."""
    return f"{name}__{st.session_state.get('fr_' + tag, 0)}"


def filter_footer(tag, active):
    """Tombol atur ulang dan penanda jumlah filter aktif."""
    n = sum(1 for a in active if a)

    def _reset():
        st.session_state["fr_" + tag] = st.session_state.get("fr_" + tag, 0) + 1

    box = st.container(key=f"ffoot_{tag}") if NEW_API else st.container()
    with box:
        c1, c2 = st.columns([1, 1])
        kw = {"icon": ":material/restart_alt:"} if NEW_API else {}
        c1.button("Atur ulang filter", key=f"reset_{tag}", on_click=_reset, **kw)
        c2.markdown(f'<span class="fchip on">{n} filter aktif</span>' if n else
                    '<span class="fchip">Tidak ada filter aktif</span>', unsafe_allow_html=True)


def pick_range(col, label, series, key):
    lo, hi = date_bounds(series)
    if lo is None:
        col.caption("Tanggal tidak tersedia")
        return None
    v = col.date_input(label, value=(lo, hi), min_value=lo, max_value=hi, key=key)
    if isinstance(v, (tuple, list)) and len(v) == 2:
        return v
    return (lo, hi)


def filter_frame(df, drange, statuses, reroute, comms=None, dests=None):
    f = df
    if drange and "transit_date" in f.columns:
        f = f[(f["transit_date"].dt.date >= drange[0]) & (f["transit_date"].dt.date <= drange[1])]
    if statuses and "transit_status_group" in f.columns:
        f = f[f["transit_status_group"].isin(statuses)]
    if reroute == "Dialihkan" and "is_rerouted" in f.columns:
        f = f[f["is_rerouted"]]
    elif reroute == "Tidak dialihkan" and "is_rerouted" in f.columns:
        f = f[~f["is_rerouted"]]
    if comms and "commodity_clean" in f.columns:
        f = f[f["commodity_clean"].isin(comms)]
    if dests and "destination_clean" in f.columns:
        f = f[f["destination_clean"].isin(dests)]
    return f


def dc_from_detail(df):
    """Tabel tujuan x komoditas dari mart detail."""
    d = df.assign(rerouted_transits=np.where(df["is_rerouted"], df["total_transits"], 0.0))
    cols = ["total_transits", "rerouted_transits", "total_transit_cost_usd",
            "total_reroute_penalty_usd", "total_asset_at_risk_usd"]
    g = d.groupby(["commodity_clean", "destination_clean", "transit_status_group"], as_index=False)[cols].sum()
    return prep_dc(g)


def filter_dc(df, statuses, comms, dests, reroute):
    f = df
    if statuses:
        f = f[f["transit_status_group"].isin(statuses)]
    if comms:
        f = f[f["commodity_clean"].isin(comms)]
    if dests:
        f = f[f["destination_clean"].isin(dests)]
    if reroute == "Dialihkan" and "rerouted_transits" in f.columns:
        f = f[f["rerouted_transits"] > 0]
    return f


# ---- Grafik ----


def style(fig, height=320, legend=True, horizontal=False, unified=False):
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=56 if horizontal else 16, t=40 if legend else 14, b=8),
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font=dict(family=FONT, size=12, color=INK),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0,
                    font=dict(size=12, color=MUTED)),
        hoverlabel=dict(bgcolor="white", font=dict(size=12, family=FONT, color=INK)),
        bargap=0.4,
        hovermode="x unified" if unified else "closest",
    )
    fig.update_xaxes(showgrid=horizontal, gridcolor=GRID, zeroline=False, linecolor=AXIS,
                     tickfont=dict(size=11, color=MUTED), title_font=dict(size=11, color=MUTED), automargin=True)
    fig.update_yaxes(showgrid=not horizontal, gridcolor=GRID, zeroline=False, linecolor=SURFACE,
                     tickfont=dict(size=11, color=MUTED), title_font=dict(size=11, color=MUTED), automargin=True)
    return fig


def fig_cost_trend(ts, gran):
    y = ts["total_transit_cost_usd"] / 1e6
    avg = float(y.mean())
    fig = go.Figure(
        go.Scatter(
            x=ts["periode"], y=y, mode="lines+markers", name="Total biaya transit",
            line=dict(color=BLUE, width=2),
            marker=dict(size=7, color=BLUE, line=dict(color=SURFACE, width=2)),
            hovertemplate="%{x|%d %b %Y}<br>Biaya: $%{y:,.1f} juta<extra></extra>",
        )
    )
    fig.add_hline(y=avg, line=dict(color=MUTED, width=1, dash="dot"))
    fig.add_annotation(x=1, xref="paper", y=avg, yref="y", text=f"Rata-rata ${avg:,.1f} juta",
                       showarrow=False, xanchor="right", yanchor="bottom", yshift=3,
                       font=dict(size=11, color=MUTED))
    style(fig, height=320, legend=False)
    fig.update_yaxes(title_text="USD juta", tickformat=",.0f", rangemode="tozero")
    fig.update_xaxes(tickformat="%b %Y" if gran == "Bulanan" else "%d %b")
    return fig


def fig_hbar(labels, values, hover, color=BLUE, colors=None, xtitle="", height=320, texts=None):
    fig = go.Figure(
        go.Bar(
            y=list(labels), x=list(values), orientation="h",
            marker_color=colors if colors is not None else color,
            text=texts, textposition="outside", cliponaxis=False, textfont=dict(size=11, color=INK),
            hovertemplate=hover + "<extra></extra>",
        )
    )
    style(fig, height=height, legend=False, horizontal=True)
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title_text=xtitle, rangemode="tozero")
    return fig


def fig_hgroup(labels, series, xtitle="", height=320):
    """Batang horizontal berkelompok; series: daftar (nama, nilai, warna, satuan_hover)."""
    fig = go.Figure()
    for name, vals, color, unit in series:
        fig.add_trace(go.Bar(
            y=list(labels), x=list(vals), orientation="h", name=name, marker_color=color,
            text=[fmt_compact(v) for v in vals], textposition="outside", cliponaxis=False,
            textfont=dict(size=11, color=INK),
            hovertemplate="%{y}<br>" + name + ": " + unit + "<extra></extra>",
        ))
    style(fig, height=height, legend=True, horizontal=True)
    fig.update_layout(barmode="group", bargap=0.3, bargroupgap=0.08)
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title_text=xtitle, rangemode="tozero")
    return fig


def fig_status_transits(d):
    """Jumlah transit per status; label memuat keterlambatan rata-rata."""
    d = d.sort_values("transits", ascending=False)
    colors = [ORANGE if "reroute" in str(n).lower() else BLUE for n in d["transit_status_group"]]
    texts = [f"{t:,.0f} transit | keterlambatan {a:,.1f} hari/transit" for t, a in zip(d["transits"], d["avg_delay"])]
    return fig_hbar(d["transit_status_group"], d["transits"], "%{y}<br>%{x:,.0f} transit",
                    colors=colors, xtitle="Jumlah transit", texts=texts, height=max(200, 62 * len(d) + 90))


COMPONENT_COLORS = {"Tol": BLUE, "Asuransi": AQUA, "Penalti pengalihan": ORANGE, "Lainnya": DEEMPH}


def fig_cost_components(items, tot):
    items = sorted(items, key=lambda x: x[1], reverse=True)
    texts = [f"{fmt_usd(v)} ({v / tot * 100:.1f}%)" if tot else fmt_usd(v) for _, v in items]
    fig = fig_hbar([n for n, _ in items], [v / 1e6 for _, v in items], "%{y}<br>$%{x:,.1f} juta",
                   colors=[COMPONENT_COLORS[n] for n, _ in items], xtitle="USD juta", texts=texts,
                   height=max(220, 56 * len(items) + 90))
    fig.update_layout(margin=dict(l=8, r=150, t=14, b=8))
    return fig


def fig_cost_by_commodity(df, with_rest):
    g = df.groupby("commodity_clean", as_index=False)[
        ["total_transit_cost_usd", "total_toll_usd", "total_insurance_cost_usd", "total_reroute_penalty_usd"]].sum()
    g["Lainnya"] = (g["total_transit_cost_usd"] - g["total_toll_usd"] - g["total_insurance_cost_usd"]
                    - g["total_reroute_penalty_usd"]).clip(lower=0)
    g = g.sort_values("total_transit_cost_usd", ascending=False)
    parts = [("Tol", "total_toll_usd"), ("Asuransi", "total_insurance_cost_usd"),
             ("Penalti pengalihan", "total_reroute_penalty_usd")] + ([("Lainnya", "Lainnya")] if with_rest else [])
    fig = go.Figure()
    for name, col in parts:
        fig.add_trace(go.Bar(y=g["commodity_clean"], x=g[col] / 1e6, orientation="h", name=name,
                             marker_color=COMPONENT_COLORS[name],
                             hovertemplate="%{y}<br>" + name + ": $%{x:,.1f} juta<extra></extra>"))
    style(fig, height=max(260, 62 * len(g) + 110), legend=True, horizontal=True)
    fig.update_layout(barmode="stack", bargap=0.35)
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title_text="USD juta", rangemode="tozero")
    return fig


def fig_escort(g):
    """Biaya rata-rata per transit menurut status pengawalan (kapal Passed)."""
    g = g.dropna(subset=["avg_cost"]).sort_values("avg_cost", ascending=False)
    fig = fig_hbar(g["naval_escort_status"], g["avg_cost"] / 1e6,
                   "%{y}<br>$%{x:,.2f} juta per transit",
                   xtitle="Biaya rata-rata per transit (USD juta)",
                   texts=[f"${c / 1e6:,.2f} juta | {d:,.1f} hari | {n:,.0f} transit"
                          for c, d, n in zip(g["avg_cost"], g["avg_delay"].fillna(0), g["transits"])],
                   height=max(200, 62 * len(g) + 90))
    fig.update_layout(margin=dict(l=8, r=260, t=14, b=8))
    return fig


def fig_commodity(comm):
    comm = comm.sort_values("total_transit_cost_usd", ascending=False)
    return fig_hgroup(
        comm["commodity_clean"],
        [("Total biaya transit", (comm["total_transit_cost_usd"] / 1e6).tolist(), BLUE, "$%{x:,.1f} juta"),
         ("Total penalti reroute", (comm["total_reroute_penalty_usd"] / 1e6).tolist(), ORANGE, "$%{x:,.1f} juta")],
        xtitle="USD juta", height=max(280, 74 * len(comm) + 90),
    )


def fig_fuel(ts):
    fig = go.Figure(go.Bar(x=ts["periode"], y=ts["total_extra_fuel_tonnes"], marker_color=ORANGE,
                           hovertemplate="%{x|%d %b %Y}<br>BBM ekstra: %{y:,.1f} ton<extra></extra>"))
    style(fig, height=280, legend=False)
    fig.update_yaxes(title_text="Ton", rangemode="tozero", tickformat=",.0f")
    fig.update_xaxes(tickformat="%d %b")
    return fig


def fig_penalty(ts):
    fig = go.Figure(go.Bar(x=ts["periode"], y=ts["total_reroute_penalty_usd"] / 1e6, marker_color=ORANGE,
                           hovertemplate="%{x|%d %b %Y}<br>Penalti: $%{y:,.1f} juta<extra></extra>"))
    style(fig, height=280, legend=False)
    fig.update_yaxes(title_text="USD juta", rangemode="tozero", tickformat=",.0f")
    fig.update_xaxes(tickformat="%d %b")
    return fig


def fig_heatmap(f_dc):
    pv = f_dc.pivot_table(index="commodity_clean", columns="destination_clean",
                          values="total_asset_at_risk_usd", aggfunc="sum", fill_value=0) / 1e6
    pv = pv.loc[pv.sum(axis=1).sort_values(ascending=False).index]
    scale = [[i / (len(SEQ) - 1), c] for i, c in enumerate(SEQ)]
    fig = go.Figure(
        go.Heatmap(
            z=pv.values, x=list(pv.columns), y=list(pv.index), colorscale=scale,
            xgap=2, ygap=2, texttemplate="%{z:,.0f}", textfont=dict(size=11),
            colorbar=dict(title=dict(text="USD juta", font=dict(size=11, color=MUTED)), thickness=10,
                          tickfont=dict(size=11, color=MUTED)),
            hovertemplate="%{y} -> %{x}<br>Aset berisiko: $%{z:,.1f} juta<extra></extra>",
        )
    )
    style(fig, height=max(300, 52 * len(pv.index) + 150), legend=False)
    fig.update_layout(margin=dict(l=8, r=16, t=90, b=8))
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(side="top", showgrid=False, tickangle=-35)
    return fig


def fig_dc_scatter(f_dc):
    g = f_dc.groupby(["commodity_clean", "destination_clean"], as_index=False)[
        ["total_transits", "total_asset_at_risk_usd"]].sum()
    fig = go.Figure()
    for i, (name, d) in enumerate(g.groupby("commodity_clean")):
        fig.add_trace(go.Scatter(
            x=d["total_transits"], y=d["total_asset_at_risk_usd"] / 1e6, mode="markers", name=str(name),
            marker=dict(size=11, color=CAT[i % len(CAT)], line=dict(color=SURFACE, width=1.5)),
            customdata=d["destination_clean"],
            hovertemplate=str(name) + " -> %{customdata}<br>Transit: %{x:,.0f}<br>Aset berisiko: $%{y:,.1f} juta<extra></extra>",
        ))
    style(fig, height=380, legend=True, horizontal=True)
    fig.update_layout(margin=dict(l=8, r=16, t=44, b=8))
    fig.update_xaxes(title_text="Jumlah transit", rangemode="tozero")
    fig.update_yaxes(title_text="Aset berisiko (USD juta)", rangemode="tozero", showgrid=True)
    return fig


def fig_import_export_ports(df):
    d = df.sort_values("total_import", ascending=False)
    return fig_hgroup(
        d["destination_clean"],
        [("Estimasi import", d["total_import"].tolist(), BLUE, "%{x:,.0f}"),
         ("Estimasi export", d["total_export"].tolist(), AQUA, "%{x:,.0f}")],
        height=max(300, 74 * len(d) + 90),
    )


def fig_seasonal(df):
    m = df.groupby(["year_num", "month_num"], as_index=False)["total_portcalls"].sum()
    fig = go.Figure()
    for yr in sorted(m["year_num"].unique()):
        d = m[m["year_num"] == yr].sort_values("month_num")
        fig.add_trace(go.Scatter(
            x=d["month_num"], y=d["total_portcalls"], mode="lines+markers", name=str(yr),
            line=dict(color=YEAR_COLORS.get(int(yr), MUTED), width=2),
            marker=dict(size=7, line=dict(color=SURFACE, width=2)),
            hovertemplate=f"{yr}" + " - %{x}<br>Port calls: %{y:,.0f}<extra></extra>",
        ))
    style(fig, height=320, legend=True)
    fig.update_xaxes(tickmode="array", tickvals=list(range(1, 13)), ticktext=MONTHS_ID)
    fig.update_yaxes(tickformat="~s", title_text="Total port calls", rangemode="tozero")
    return fig


def fig_import_export_trend(df):
    m = df.groupby(["year_num", "month_num"], as_index=False)[["total_import", "total_export"]].sum()
    m["tgl"] = pd.to_datetime(dict(year=m["year_num"], month=m["month_num"], day=1))
    m = m.sort_values("tgl")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=m["tgl"], y=m["total_import"], name="Estimasi import", mode="lines",
                             line=dict(color=BLUE, width=2),
                             hovertemplate="%{x|%b %Y}<br>Import: %{y:,.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=m["tgl"], y=m["total_export"], name="Estimasi export", mode="lines",
                             line=dict(color=AQUA, width=2),
                             hovertemplate="%{x|%b %Y}<br>Export: %{y:,.0f}<extra></extra>"))
    style(fig, height=320, legend=True, unified=True)
    fig.update_yaxes(tickformat="~s", rangemode="tozero")
    fig.update_xaxes(tickformat="%b %Y")
    return fig


def fig_traffic_main(t):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=t["transit_date"], y=t["n_total"], name="Kapal per hari", mode="lines",
                             line=dict(color=BLUE_LIGHT, width=1.5),
                             hovertemplate="Kapal/hari: %{y:,.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=t["transit_date"], y=t["ma7"], name="Rata-rata 7 hari (MA-7)", mode="lines",
                             line=dict(color=BLUE, width=2.5),
                             hovertemplate="MA-7: %{y:,.1f}<extra></extra>"))
    base_col = "pre_crisis_baseline_median" if t["pre_crisis_baseline_median"].notna().any() else "baseline_median"
    if t[base_col].notna().any():
        fig.add_trace(go.Scatter(x=t["transit_date"], y=t[base_col], name="Median baseline pra-krisis",
                                 mode="lines", line=dict(color=MUTED, width=1.5, dash="dot"),
                                 hovertemplate="Baseline: %{y:,.1f}<extra></extra>"))
    style(fig, height=340, legend=True, unified=True)
    fig.update_yaxes(title_text="Kapal per hari", rangemode="tozero")
    fig.update_xaxes(tickformat="%d %b %Y")
    return fig


def fig_traffic_mix(t):
    fig = go.Figure()
    fig.add_trace(go.Bar(x=t["transit_date"], y=t["n_tanker"], name="Tanker", marker_color=BLUE,
                         hovertemplate="Tanker: %{y:,.0f}<extra></extra>"))
    fig.add_trace(go.Bar(x=t["transit_date"], y=t["n_cargo"], name="Kargo", marker_color=AQUA,
                         hovertemplate="Kargo: %{y:,.0f}<extra></extra>"))
    style(fig, height=300, legend=True, unified=True)
    fig.update_layout(barmode="stack", bargap=0.15)
    fig.update_yaxes(title_text="Kapal per hari", rangemode="tozero")
    fig.update_xaxes(tickformat="%d %b")
    return fig


def _overlap_style(fig, w, ytitle, tick_fmt=",.0f"):
    style(fig, height=210, legend=False)
    fig.update_layout(margin=dict(l=78, r=16, t=14, b=8))
    pad = pd.Timedelta(days=4)
    fig.update_xaxes(range=[w["minggu"].min() - pad, w["minggu"].max() + pad], tickformat="%d %b")
    fig.update_yaxes(title_text=ytitle, rangemode="tozero", tickformat=tick_fmt)
    return fig


def fig_overlap_traffic(w):
    fig = go.Figure(go.Scatter(x=w["minggu"], y=w["kapal"], mode="lines+markers", name="Kapal per hari",
                               line=dict(color=BLUE, width=2.5), marker=dict(size=7, line=dict(color=SURFACE, width=2)),
                               hovertemplate="Minggu %{x|%d %b %Y}<br>%{y:,.1f} kapal/hari<extra></extra>"))
    if w["baseline"].notna().any():
        fig.add_trace(go.Scatter(x=w["minggu"], y=w["baseline"], mode="lines", name="Baseline pra-krisis",
                                 line=dict(color=MUTED, width=1.5, dash="dot"),
                                 hovertemplate="Baseline: %{y:,.1f}<extra></extra>"))
    return _overlap_style(fig, w, "Kapal/hari", ",.0f")


def fig_overlap_reroute(w):
    fig = go.Figure(go.Scatter(x=w["minggu"], y=w["reroute_pct"], mode="lines+markers", name="Porsi dialihkan",
                               line=dict(color=ORANGE, width=2.5), marker=dict(size=7, line=dict(color=SURFACE, width=2)),
                               hovertemplate="Minggu %{x|%d %b %Y}<br>%{y:,.1f}% transit dialihkan<extra></extra>"))
    return _overlap_style(fig, w, "% dialihkan", ",.0f")


def fig_overlap_cost(w):
    fig = go.Figure(go.Bar(x=w["minggu"], y=w["cost"] / 1e6, marker_color=BLUE, name="Total biaya",
                           hovertemplate="Minggu %{x|%d %b %Y}<br>$%{y:,.1f} juta<extra></extra>"))
    return _overlap_style(fig, w, "USD juta", ",.0f")


def fig_baseline_pct(t, thr=None):
    fig = go.Figure(go.Scatter(
        x=t["transit_date"], y=t["pct_of_pre_crisis_baseline"], mode="lines", name="% baseline pra-krisis",
        line=dict(color=BLUE, width=2.5),
        hovertemplate="%{x|%d %b %Y}<br>%{y:,.1f}% dari baseline<extra></extra>",
    ))
    fig.add_hline(y=100, line=dict(color=MUTED, width=1, dash="dot"))
    fig.add_annotation(x=0, xref="paper", y=100, yref="y", text="Baseline pra-krisis = 100%",
                       showarrow=False, xanchor="left", yanchor="bottom", yshift=3,
                       font=dict(size=11, color=MUTED))
    if thr is not None:
        fig.add_hline(y=thr, line=dict(color=ORANGE, width=1.5, dash="dash"))
        fig.add_annotation(x=1, xref="paper", y=thr, yref="y", text=f"Ambang peringatan {thr}%",
                           showarrow=False, xanchor="right", yanchor="top", yshift=-3,
                           font=dict(size=11, color=ORANGE))
    style(fig, height=300, legend=False)
    fig.update_yaxes(title_text="% dari baseline", rangemode="tozero", ticksuffix="%")
    fig.update_xaxes(tickformat="%d %b")
    return fig


def fig_cargo_types(t):
    cols = [("n_container", "Kontainer"), ("n_dry_bulk", "Curah kering"),
            ("n_general_cargo", "Kargo umum"), ("n_roro", "Ro-Ro")]
    fig = go.Figure()
    for i, (c, name) in enumerate([c for c in cols if c[0] in t.columns and t[c[0]].notna().any()]):
        fig.add_trace(go.Bar(x=t["transit_date"], y=t[c], name=name, marker_color=CAT[i],
                             hovertemplate=name + ": %{y:,.0f}<extra></extra>"))
    style(fig, height=300, legend=True, unified=True)
    fig.update_layout(barmode="stack", bargap=0.15)
    fig.update_yaxes(title_text="Kapal per hari", rangemode="tozero")
    fig.update_xaxes(tickformat="%d %b")
    return fig


# ---- Halaman ----


def risk_hero_answer(kp, g):
    """Kalimat jawaban hero halaman risiko dari angka pada filter aktif."""
    try:
        yes, no = g.loc[True], g.loc[False]
        total_cost = yes["cost"] + no["cost"]
        share_c = yes["cost"] / total_cost * 100 if total_cost else 0
        ratio = yes["avg_cost"] / no["avg_cost"] if no["avg_cost"] > 0 else None
        txt = (f"**{kp['reroute_share']:.1f}%** transit dialihkan dan menyumbang **{share_c:.1f}%** dari total biaya. ")
        if ratio:
            txt += f"Biaya rata-rata per transit dialihkan sekitar **{ratio:.1f}x lipat** dibanding yang tidak dialihkan. "
        txt += "Angka berasal dari data skenario simulasi."
        return txt
    except Exception:
        log.warning("Kalimat hero risiko tidak dapat disusun", exc_info=True)
        return "Pilih rentang dan filter di atas untuk melihat ringkasan biaya, pengalihan rute, dan aset berisiko."


def page_risk(df_risk, df_dc, df_detail):
    has_detail = df_detail is not None
    base = df_detail if has_detail else df_risk
    if base.empty:
        st.warning("Mart risiko kosong. Jalankan ETL dan refresh materialized view.")
        return

    comm_src = df_detail if has_detail else df_dc
    status_opts = sorted(base["transit_status_group"].dropna().unique().tolist())
    gran_default = default_granularity(base)
    with st.expander("Filter", expanded=True):
        c1, c2, c3 = st.columns([1.2, 1.3, 1.6])
        drange = pick_range(c1, "Rentang tanggal", base["transit_date"], fk("risk", "r_date"))
        sel_status = c2.multiselect("Status transit", status_opts, default=status_opts, key=fk("risk", "r_status"))
        reroute = c3.selectbox("Status pengalihan rute", ["Semua", "Dialihkan", "Tidak dialihkan"], key=fk("risk", "r_rr"))
        d1, d2, d3 = st.columns([1.2, 1.3, 1.6])
        sel_comm = d1.multiselect("Komoditas", sorted(comm_src["commodity_clean"].dropna().unique().tolist()),
                                  key=fk("risk", "r_comm"))
        sel_dest = d2.multiselect("Tujuan tercatat", sorted(comm_src["destination_clean"].dropna().unique().tolist()),
                                  key=fk("risk", "r_dest"))
        gran = d3.radio("Agregasi waktu", ["Harian", "Mingguan", "Bulanan"],
                        index=["Harian", "Mingguan", "Bulanan"].index(gran_default), key=fk("risk", "r_gran"), horizontal=True)
        if not has_detail:
            st.caption("Mode fallback: filter komoditas dan tujuan hanya memengaruhi panel 4. "
                       "Buat mart.mv_hormuz_risk_detail agar berlaku ke semua panel (lihat docstring app.py).")
        filter_footer("risk", [
            drange is not None and tuple(drange) != tuple(date_bounds(base["transit_date"])),
            set(sel_status) != set(status_opts), reroute != "Semua", bool(sel_comm), bool(sel_dest)])

    f = filter_frame(base, drange, sel_status, reroute,
                     sel_comm if has_detail else None, sel_dest if has_detail else None)
    f_dc = filter_dc(df_dc, sel_status, sel_comm, sel_dest, reroute)
    if f.empty:
        st.warning("Tidak ada data untuk kombinasi filter ini. Longgarkan filter.")
        return

    kp = kpis(f)
    kp_prev = None
    if drange:
        fp = filter_frame(base, previous_range(drange), sel_status, reroute,
                          sel_comm if has_detail else None, sel_dest if has_detail else None)
        if not fp.empty:
            kp_prev = kpis(fp)
    pv = kp_prev or {}
    try:
        g_hero = route_compare(f)
    except Exception:
        log.warning("Perbandingan rute untuk hero gagal", exc_info=True)
        g_hero = None
    asset_delta = delta_pct(kp["asset"], pv.get("asset")) if kp_prev else ""
    period_txt = (f"{drange[0]:%d/%m/%Y} - {drange[1]:%d/%m/%Y}" if drange and len(drange) == 2 else "Semua periode")
    hero("Total aset berisiko", fmt_usd(kp["asset"]), f"{kp['transits']:,.0f} transit",
         asset_delta or "Lambung kapal + kargo (skenario)",
         "Seberapa besar risiko di Selat Hormuz, dan apa yang perlu ditindaklanjuti?", "",
         risk_hero_answer(kp, g_hero) if g_hero is not None else risk_hero_answer(kp, None),
         [(f"Periode {period_txt}", False), ("Data skenario simulasi", True),
          (f"{kp['rerouted']:,.0f} transit dialihkan", False)])
    kpi_row([
        ("Total biaya transit", fmt_usd(kp["cost"]),
         delta_pct(kp["cost"], pv.get("cost")) or f"{kp['transits']:,.0f} transit", ""),
        ("Rata-rata biaya per transit", fmt_usd(kp["avg_cost"]),
         delta_pct(kp["avg_cost"], pv.get("avg_cost")) or "Total biaya / jumlah transit", ""),
        ("Transit dialihkan", f"{kp['rerouted']:,.0f}",
         (f"{kp['reroute_share']:.1f}% dari transit | " + delta_pp(kp["reroute_share"], pv.get("reroute_share")))
         if kp_prev else f"{kp['reroute_share']:.1f}% dari transit", "warm"),
        ("Penalti pengalihan rute", fmt_usd(kp["penalty"]),
         f"{fmt_usd(kp['penalty'] / kp['rerouted']) if kp['rerouted'] else '$0'} / transit dialihkan", "cool"),
    ])
    if kp_prev is None:
        st.caption("Perbandingan dengan periode sebelumnya tampil bila ada data pada rentang tepat sebelum tanggal awal "
                   "yang dipilih (periode sebelumnya = rentang dengan panjang sama).")
    avg_pen = kp["penalty"] / kp["rerouted"] if kp["rerouted"] else 0.0
    strip([
        ("Hari keterlambatan", f"{kp['delay_days']:,.0f} hari (rata-rata {kp['avg_delay']:.2f}/transit)"),
        ("Estimasi kargo", fmt_usd(kp["cargo"])),
        ("BBM ekstra", f"{kp['fuel']:,.1f} ton"),
        *([("Biaya asuransi", fmt_usd(float(f["total_insurance_cost_usd"].sum()))),
           ("Kenaikan premi rata-rata", f"{float(f['premium_wsum'].sum()) / kp['transits']:.1f}%")]
          if has_detail and has_ext(f) and kp["transits"] else []),
    ])

    ts = period_series(f, gran, ["total_transit_cost_usd", "total_reroute_penalty_usd", "total_extra_fuel_tonnes"])
    g = route_compare(f)

    with panel(1, f"Tren total biaya transit ({gran.lower()})",
               PANEL_NOTES["r1"], sim=True):
        show(fig_cost_trend(ts, gran), key="r_p1")
        table_view(ts.rename(columns={"periode": "Periode"}), "tren_biaya_transit.csv")

    with panel(2, "Biaya: dialihkan vs tidak dialihkan",
               PANEL_NOTES["r2"], sim=True):
        compare_rows(g)
        table_view(g.reset_index().rename(columns={"is_rerouted": "dialihkan"}), "perbandingan_rute.csv")

    with panel(3, "Transit dan keterlambatan per status",
               PANEL_NOTES["r3"], sim=True):
        d = delay_by_status(f)
        fig3 = fig_status_transits(d)
        fig3.update_layout(margin=dict(l=8, r=230, t=14, b=8))
        show(fig3, key="r_p3")
        rows = delay_insights(d)
        if rows:
            body = "".join(f'<div class="ins-row"><div class="ins-k">{html.escape(k)}</div>'
                           f'<div class="ins-v">{html.escape(v)}</div></div>' for k, v in rows)
            st.markdown(f'<div class="ins">{body}</div>', unsafe_allow_html=True)
        table_view(d, "keterlambatan_status.csv")

    with panel(4, "Biaya & penalti per komoditas", PANEL_NOTES["r4"], sim=True):
        comm_frame = f if has_detail else f_dc
        comm = by_dim(comm_frame, "commodity_clean") if not comm_frame.empty else pd.DataFrame()
        if comm.empty:
            st.info("Tidak ada data komoditas pada filter ini.")
        else:
            show(fig_commodity(comm), key="r_p4")
            table_view(comm, "biaya_penalti_komoditas.csv")

    with panel(5, "Penalti dan bahan bakar tambahan per periode", PANEL_NOTES["r5"], sim=True):
        tab_a, tab_b = st.tabs(["Penalti reroute (USD juta)", "Bahan bakar ekstra (ton)"])
        with tab_a:
            show(fig_penalty(ts), key="r_p5a")
        with tab_b:
            show(fig_fuel(ts), key="r_p5b")

    if has_detail and has_ext(f):
        tot, items, overlap = cost_components(f)
        with panel(6, "Komposisi biaya transit", PANEL_NOTES["r6"], sim=True):
            tab_a, tab_b = st.tabs(["Total periode", "Per komoditas"])
            with tab_a:
                show(fig_cost_components(items, tot), key="r_p6a")
                if overlap:
                    st.caption("Komponen tol, asuransi, dan penalti melebihi total biaya pada data ini, jadi bagian 'Lainnya' "
                               "tidak ditampilkan. Periksa definisi total biaya pada sumber.")
            with tab_b:
                show(fig_cost_by_commodity(f, with_rest=not overlap), key="r_p6b")
            table_view(pd.DataFrame([{"Komponen": n, "USD": v, "Porsi (%)": round(v / tot * 100, 1) if tot else 0.0}
                                     for n, v in items]), "komposisi_biaya.csv")

        if "transit_status" in f.columns:
            passed = f[f["transit_status"].astype(str).str.startswith("Passed")]
        else:
            passed = f[f["transit_status_group"].astype(str).str.startswith("Passed")]
        no_escort = f[~f.index.isin(passed.index)]["total_transits"].sum()
        et = escort_table(passed) if not passed.empty else pd.DataFrame()
        if not et.empty:
            et["naval_escort_status"] = et["naval_escort_status"].replace({"Tidak diketahui": "Tanpa data pengawalan"})
        with panel(7, "Biaya dan keterlambatan menurut status pengawalan",
                   PANEL_NOTES["r7"], sim=True):
            if len(et) < 2:
                st.info("Belum ada cukup variasi status pengawalan pada kapal yang lolos untuk dibandingkan.")
            else:
                show(fig_escort(et), key="r_p7")
                st.caption(f"{no_escort:,.0f} transit dialihkan atau tertahan tidak ikut dibandingkan karena sumber tidak "
                           "mencatat status pengawalannya. Label batang: biaya rata-rata, keterlambatan rata-rata per transit, jumlah transit.")
                rows = escort_insights(et)
                if rows:
                    body = "".join(f'<div class="ins-row"><div class="ins-k">{html.escape(k)}</div>'
                                   f'<div class="ins-v">{html.escape(v)}</div></div>' for k, v in rows)
                    st.markdown(f'<div class="ins">{body}</div>', unsafe_allow_html=True)
                table_view(et.drop(columns=["rerouted", "reroute_share"]).rename(columns={
                    "naval_escort_status": "Status pengawalan", "transits": "Transit", "cost": "Total biaya (USD)",
                    "delay_days": "Hari keterlambatan", "avg_cost": "Biaya rata-rata (USD)",
                    "avg_delay": "Keterlambatan rata-rata"}), "pengawalan_kapal_lolos.csv")

    insight_card("Temuan & rekomendasi", risk_insights(g))

    dictionary([
        {"Indikator": "Total biaya transit", "Rumus / aturan": "SUM(total_transit_cost_usd)",
         "Sumber": "mart.mv_hormuz_daily_risk_summary"},
        {"Indikator": "Rata-rata biaya per transit", "Rumus / aturan": "Total biaya / SUM(total_transits)",
         "Sumber": "mart.mv_hormuz_daily_risk_summary"},
        {"Indikator": "Total hari keterlambatan", "Rumus / aturan": "SUM(avg_days_delayed x total_transits)",
         "Sumber": "mart.mv_hormuz_daily_risk_summary"},
        {"Indikator": "Transit dialihkan", "Rumus / aturan": "SUM(total_transits) dengan is_rerouted = true",
         "Sumber": "mart.mv_hormuz_daily_risk_summary"},
        {"Indikator": "Penalti reroute", "Rumus / aturan": "SUM(total_reroute_penalty_usd), dilaporkan terpisah (aturan TB-02)",
         "Sumber": "mart.mv_hormuz_daily_risk_summary"},
        {"Indikator": "Komposisi biaya", "Rumus / aturan": "Tol + asuransi + penalti pengalihan; 'Lainnya' = total biaya dikurangi tiga komponen itu",
         "Sumber": "mart.mv_hormuz_risk_detail"},
        {"Indikator": "Status pengawalan", "Rumus / aturan": "Transit dialihkan / total transit per naval_escort_status",
         "Sumber": "mart.mv_hormuz_risk_detail"},
        {"Indikator": "Aset berisiko", "Rumus / aturan": "SUM(total_asset_at_risk_usd), data skenario simulasi",
         "Sumber": "mart.mv_hormuz_daily_risk_summary"},
    ])


def page_exposure(df_dc, df_detail=None):
    if df_dc.empty:
        st.warning("Mart tujuan & komoditas kosong.")
        return
    has_detail = df_detail is not None and not df_detail.empty
    opts = dc_from_detail(df_detail) if has_detail else df_dc
    with st.expander("Filter", expanded=True):
        c0, c1, c2, c3, c4 = st.columns([1.3, 1.3, 1.3, 1.3, 1.1])
        drange = None
        if has_detail:
            drange = pick_range(c0, "Rentang tanggal", df_detail["transit_date"], fk("exp", "e_date"))
        else:
            c0.caption("Rentang tanggal aktif setelah mart.mv_hormuz_risk_detail dibuat.")
        status_opts = sorted(opts["transit_status_group"].dropna().unique().tolist())
        sel_status = c1.multiselect("Status transit", status_opts, default=status_opts, key=fk("exp", "e_status"))
        sel_comm = c2.multiselect("Komoditas", sorted(opts["commodity_clean"].dropna().unique().tolist()), key=fk("exp", "e_comm"))
        sel_dest = c3.multiselect("Tujuan tercatat", sorted(opts["destination_clean"].dropna().unique().tolist()),
                                  key=fk("exp", "e_dest"))
        reroute = c4.selectbox("Status pengalihan rute", ["Semua", "Dialihkan"], key=fk("exp", "e_rr"))
        filter_footer("exp", [
            drange is not None and tuple(drange) != tuple(date_bounds(df_detail["transit_date"])),
            set(sel_status) != set(status_opts), bool(sel_comm), bool(sel_dest), reroute != "Semua"])
    base_dc = dc_from_detail(filter_frame(df_detail, drange, None, "Semua")) if has_detail else df_dc
    f = filter_dc(base_dc, sel_status, sel_comm, sel_dest, reroute)
    if f.empty or f["total_asset_at_risk_usd"].sum() <= 0:
        st.warning("Tidak ada data aset berisiko pada filter ini.")
        return

    total_asset = float(f["total_asset_at_risk_usd"].sum())
    ident = is_identified(f["destination_clean"])
    asset_unid = float(f.loc[~ident, "total_asset_at_risk_usd"].sum()) / total_asset * 100
    tr_total = float(f["total_transits"].sum())
    tr_ident = float(f.loc[ident, "total_transits"].sum()) / tr_total * 100 if tr_total else 0.0
    comm = by_dim(f, "commodity_clean").sort_values("total_asset_at_risk_usd", ascending=False)

    kpi_row([
        ("Total aset berisiko", fmt_usd(total_asset), "Pada filter aktif", "cool"),
        ("Komoditas teratas", str(comm.iloc[0]["commodity_clean"]),
         f"{comm.iloc[0]['total_asset_at_risk_usd'] / total_asset * 100:.1f}% dari total aset", ""),
        ("Aset pada tujuan tidak teridentifikasi", f"{asset_unid:.1f}%", "Hidden / Global Port", "warm"),
    ])
    strip([("Transit dengan tujuan teridentifikasi", f"{tr_ident:.1f}%")])

    with panel(1, "Aset berisiko per komoditas", PANEL_NOTES["e1"], sim=True):
        show(fig_hbar(comm["commodity_clean"], comm["total_asset_at_risk_usd"] / 1e6,
                      "%{y}<br>$%{x:,.1f} juta", xtitle="USD juta",
                      texts=[f"{v / 1e6:,.0f}" for v in comm["total_asset_at_risk_usd"]],
                      height=max(220, 56 * len(comm) + 90)), key="e_p1")
        table_view(comm, "aset_per_komoditas.csv")

    with panel(2, "Aset berisiko per pelabuhan tujuan", PANEL_NOTES["e2"], sim=True):
        dest = by_dim(f[ident], "destination_clean").sort_values("total_asset_at_risk_usd", ascending=False)
        if dest.empty:
            st.info("Tidak ada tujuan teridentifikasi pada filter ini.")
        else:
            show(fig_hbar(dest["destination_clean"], dest["total_asset_at_risk_usd"] / 1e6,
                          "%{y}<br>$%{x:,.1f} juta", xtitle="USD juta",
                          texts=[f"{v / 1e6:,.0f}" for v in dest["total_asset_at_risk_usd"]],
                          height=max(220, 56 * len(dest) + 90)), key="e_p2")
            table_view(dest, "aset_per_tujuan.csv")

    with panel(3, "Komoditas x tujuan",
               PANEL_NOTES["e3"], sim=True):
        tab_h, tab_s = st.tabs(["Peta panas", "Diagram pencar"])
        with tab_h:
            st.caption("Semakin gelap = aset berisiko semakin besar (USD juta). Cocok untuk melihat pola seluruh pasangan.")
            show(fig_heatmap(f), key="e_p3")
        with tab_s:
            st.caption("Satu titik = satu pasangan komoditas-tujuan. Makin ke kanan = makin banyak transit, makin ke atas = "
                       "aset berisiko makin besar. Titik tinggi dengan transit sedikit berarti aset per transit besar.")
            show(fig_dc_scatter(f), key="e_p3s")

    if has_detail and has_ext(df_detail):
        fd = filter_frame(df_detail, drange, sel_status, reroute, sel_comm, sel_dest)
        if not fd.empty and fd["total_asset_at_risk_usd"].sum() > 0:
            tot_asset = float(fd["total_asset_at_risk_usd"].sum())
            with panel(4, "Aset berisiko menurut bendera kapal dan benua",
                       PANEL_NOTES["e4"], sim=True):
                tab_f, tab_c = st.tabs(["Bendera kapal (10 teratas)", "Benua"])
                for tab, col, label, topn, key in [(tab_f, "flag", "bendera", 10, "e_p4f"),
                                                   (tab_c, "continent", "benua", 12, "e_p4c")]:
                    with tab:
                        d = (fd.groupby(col, as_index=False)["total_asset_at_risk_usd"].sum()
                             .sort_values("total_asset_at_risk_usd", ascending=False).head(topn))
                        show(fig_hbar(d[col], d["total_asset_at_risk_usd"] / 1e6, "%{y}<br>$%{x:,.1f} juta",
                                      xtitle="USD juta",
                                      texts=[f"{v / 1e6:,.0f} ({v / tot_asset * 100:.1f}%)" for v in d["total_asset_at_risk_usd"]],
                                      height=max(220, 46 * len(d) + 90)), key=key)
                        table_view(d.rename(columns={col: label.capitalize(), "total_asset_at_risk_usd": "Aset berisiko (USD)"}),
                                   f"aset_per_{label}.csv")

    insight_card("Temuan & rekomendasi", exposure_insights(f))
    dictionary([
        {"Indikator": "Bendera kapal dan benua", "Rumus / aturan": "SUM(total_asset_at_risk_usd) per flag dan continent",
         "Sumber": "mart.mv_hormuz_risk_detail"},
        {"Indikator": "Aset berisiko", "Rumus / aturan": "SUM(total_asset_at_risk_usd) per komoditas / tujuan; bila mart detail ada, difilter menurut tanggal",
         "Sumber": "mart.mv_hormuz_risk_detail (cadangan: mv_hormuz_destination_commodity_risk)"},
        {"Indikator": "Tujuan teridentifikasi", "Rumus / aturan": "Tujuan selain Hidden, Hidden/Private, Global Port",
         "Sumber": "mart.mv_hormuz_destination_commodity_risk"},
    ])


def ports_insights(df, df_map=None):
    """Temuan halaman aktivitas pelabuhan."""
    if df is None or df.empty:
        return None
    tv = float(df["total_trade_volume"].sum())
    if tv <= 0:
        return None
    ports = (df.groupby(["portname", "is_hormuz_mapped_port"], as_index=False)["total_trade_volume"].sum()
             .sort_values("total_trade_volume", ascending=False))
    top = ports.iloc[0]
    top_share = top["total_trade_volume"] / tv * 100
    second = ""
    if len(ports) > 1:
        s2 = ports.iloc[1]
        second = f", diikuti {s2['portname']} ({s2['total_trade_volume'] / tv * 100:.1f}%)"
    m = df.groupby(["year_num", "month_num"], as_index=False)["total_portcalls"].sum()
    peak = m.loc[m["total_portcalls"].idxmax()]
    peak_txt = f"{MONTHS_ID[int(peak['month_num']) - 1]} {int(peak['year_num'])} ({peak['total_portcalls']:,.0f} port calls)"
    mapped_share = float(df.loc[df["is_hormuz_mapped_port"], "total_trade_volume"].sum()) / tv * 100
    top3_share = float(ports["total_trade_volume"].head(3).sum()) / tv * 100
    why = f"Tiga pelabuhan teratas menguasai {top3_share:.1f}% volume perdagangan pada filter ini."
    if df_map is not None and not df_map.empty:
        imp, exp = float(df_map["total_import"].sum()), float(df_map["total_export"].sum())
        calls = float(df_map["total_portcalls"].sum())
        tanker = float(df_map["tanker_portcalls"].sum())
        if imp > 0 and exp > 0:
            lean = "export" if exp > imp else "import"
            why += f" Pada pelabuhan terpetakan Hormuz, {lean} lebih besar (export {exp / imp:.2f}x import)"
            why += f" dan tanker {tanker / calls * 100:.1f}% dari port calls." if calls > 0 else "."
    return [
        ("Apa yang terjadi",
         f"Pelabuhan dengan volume perdagangan terbesar adalah {top['portname']} "
         f"({top_share:.1f}% dari total){second}. Port calls tertinggi terjadi pada {peak_txt}."),
        ("Mengapa terjadi", why),
        ("Apa dampaknya",
         f"Jika pelabuhan terpetakan Hormuz terganggu, sekitar {mapped_share:.1f}% volume perdagangan pada filter ini "
         f"ikut terpengaruh. Tiga pelabuhan teratas sendiri sudah mencakup {top3_share:.1f}% volume."),
        ("Rekomendasi",
         "Operasional: jadikan pelabuhan teratas dan pola musiman sebagai acuan kapasitas serta jadwal rute alternatif. "
         "Risiko: bandingkan pelabuhan terpetakan dengan lalu lintas terbaru di halaman Lalu lintas. "
         "Catatan: data pelabuhan berhenti pada 27/10/2024, jadi ini pembanding kondisi normal."),
    ]


def page_ports(df_map):

    st.markdown("##### Pelabuhan tujuan yang terpetakan ke transit Hormuz")
    if df_map.empty:
        st.info("Belum ada pelabuhan terpetakan.")
    else:
        kpi_row([
            ("Port calls (terpetakan)", f"{df_map['total_portcalls'].sum():,.0f}", "Baseline historis", "cool"),
            ("Estimasi import (AIS)", fmt_compact(df_map["total_import"].sum()), "Bukan data bea cukai", "cool"),
            ("Estimasi export (AIS)", fmt_compact(df_map["total_export"].sum()), "Bukan data bea cukai", "good"),
        ])
        strip([("Tanker calls", f"{df_map['tanker_portcalls'].sum():,.0f}")])
        with panel(1, "Pelabuhan terpetakan", PANEL_NOTES["p1"]):
            tab_a, tab_b = st.tabs(["Import vs export", "Port calls"])
            with tab_a:
                show(fig_import_export_ports(df_map), key="p_p1")
            with tab_b:
                d = df_map.sort_values("total_portcalls", ascending=False)
                show(fig_hbar(d["destination_clean"], d["total_portcalls"], "%{y}<br>%{x:,.0f} port calls",
                              xtitle="Port calls", texts=[fmt_compact(v) for v in d["total_portcalls"]],
                              height=max(220, 56 * len(d) + 90)), key="p_p2")
            table_view(df_map, "pelabuhan_terpetakan.csv")

    st.markdown("##### Aktivitas bulanan 2019-2024")
    years_avail = [2024, 2023, 2022, 2021, 2020, 2019]
    with st.expander("Filter", expanded=True):
        f1, f2, f3, f4 = st.columns([1.4, 1.3, 1.3, 1])
        sel_years = f1.multiselect("Tahun", years_avail, default=[2024, 2023], key=fk("port", "p_years"))
        df = load_monthly_ports(tuple(sel_years))
        countries = sorted(df["country"].dropna().unique().tolist()) if not df.empty else []
        sel_c = f2.multiselect("Negara", countries, key=fk("port", "p_country"))
        if sel_c and not df.empty:
            df = df[df["country"].isin(sel_c)]
        ports = sorted(df["portname"].dropna().unique().tolist()) if not df.empty else []
        sel_p = f3.multiselect("Pelabuhan", ports, key=fk("port", "p_port"))
        if sel_p and not df.empty:
            df = df[df["portname"].isin(sel_p)]
        only_map = f4.checkbox("Hanya terpetakan Hormuz", value=False, key=fk("port", "p_only"))
        if only_map and not df.empty:
            df = df[df["is_hormuz_mapped_port"]]
        filter_footer("port", [
            set(sel_years) != {2024, 2023}, bool(sel_c), bool(sel_p), only_map])
    if df.empty:
        st.info("Tidak ada data aktivitas pelabuhan untuk filter aktif.")
        return

    kpi_row([
        ("Total port calls", f"{df['total_portcalls'].sum():,.0f}", "Seluruh jenis kapal", "cool"),
        ("Cargo calls", f"{df['cargo_portcalls'].sum():,.0f}", "Kapal kargo", "cool"),
        ("Estimasi volume perdagangan", fmt_compact(df["total_trade_volume"].sum()), "Import + export (AIS)", "good"),
    ])
    strip([("Container calls", f"{df['container_portcalls'].sum():,.0f}")])

    with panel(2, "Pola bulanan", PANEL_NOTES["p2"]):
        tab_a, tab_b = st.tabs(["Port calls per tahun (musiman)", "Import & export bulanan"])
        with tab_a:
            show(fig_seasonal(df), key="p_p3")
        with tab_b:
            show(fig_import_export_trend(df), key="p_p5")

    with panel(3, "10 pelabuhan teratas menurut volume perdagangan",
               PANEL_NOTES["p3"]):
        legend_chips([(BLUE, "Terpetakan ke tujuan Hormuz"), (DEEMPH, "Pelabuhan konteks")])
        top = (df.groupby(["portid", "portname", "country", "is_hormuz_mapped_port"], as_index=False)
               [["total_portcalls", "total_import", "total_export", "total_trade_volume"]].sum()
               .sort_values("total_trade_volume", ascending=False).head(10))
        show(fig_hbar(top["portname"], top["total_trade_volume"], "%{y}<br>Volume: %{x:,.0f}",
                      colors=[BLUE if m else DEEMPH for m in top["is_hormuz_mapped_port"]],
                      texts=[fmt_compact(v) for v in top["total_trade_volume"]],
                      xtitle="Estimasi volume", height=max(220, 44 * len(top) + 90)), key="p_p4")
        table_view(top, "top_pelabuhan.csv", "Lihat tabel 10 pelabuhan teratas")
    insight_card("Temuan & rekomendasi", ports_insights(df, df_map))
    dictionary([
        {"Indikator": "Port calls & estimasi import/export",
         "Rumus / aturan": "Agregasi bulanan dari harian; estimasi AIS, bukan statistik bea cukai",
         "Sumber": "mart.mv_port_activity_monthly"},
        {"Indikator": "Pelabuhan terpetakan Hormuz", "Rumus / aturan": "Terhubung lewat cln.cln_map_destination_port",
         "Sumber": "mart.mv_hormuz_mapped_ports_summary"},
    ])


def page_traffic(df_trend, df_risk=None):
    if df_trend.empty:
        st.warning("Mart tren kosong.")
        return
    with st.expander("Filter", expanded=True):
        c1, c2, c3 = st.columns([1.5, 1.5, 2.5])
        drange = pick_range(c1, "Rentang tanggal chokepoint", df_trend["transit_date"], fk("traf", "t_date"))
        thr = c2.slider("Ambang peringatan (% baseline)", 10, 100, 50, 5, key=fk("traf", "t_thr"))
        c3.caption("MA-7 = rata-rata bergerak 7 hari. Baseline = median lalu lintas sebelum krisis. "
                   "Ambang dipakai untuk menandai hari yang jauh lebih sepi dari normal.")
        filter_footer("traf", [
            drange is not None and tuple(drange) != tuple(date_bounds(df_trend["transit_date"])), thr != 50])
    t = df_trend
    if drange:
        t = t[(t["transit_date"].dt.date >= drange[0]) & (t["transit_date"].dt.date <= drange[1])]
    if t.empty:
        st.warning("Tidak ada data pada rentang tanggal ini.")
        return
    t = t.sort_values("transit_date")
    last = t.iloc[-1]
    periods, low_pct, low_day = low_periods(t, thr)
    pct = last["pct_of_pre_crisis_baseline"]

    kpi_row([
        ("Rata-rata kapal per hari", f"{t['n_total'].mean():.1f}", "Semua tipe kapal", "cool"),
        ("% baseline pra-krisis", "-" if pd.isna(pct) else f"{pct:.1f}%", f"Per {last['transit_date']:%d/%m/%Y}", "warm"),
        ("MA-7 terendah", "-" if low_pct is None else f"{low_pct:.1f}%",
         "% baseline" if low_day is None else f"% baseline, {low_day:%d/%m/%Y}", "warm"),
    ])
    strip([
        ("Tanker per hari", f"{t['n_tanker'].mean():.1f}"),
        ("Kargo per hari", f"{t['n_cargo'].mean():.1f}"),
        ("MA-7 terakhir", "-" if pd.isna(last["ma7"]) else f"{last['ma7']:.1f}"),
        *([("Hari di bawah ambang", f"{int((t['pct_of_pre_crisis_baseline'] < thr).sum())} dari "
                                    f"{int(t['pct_of_pre_crisis_baseline'].notna().sum())} hari")]
          if t["pct_of_pre_crisis_baseline"].notna().any() else []),
    ])

    with panel(1, "Kapal per hari vs rata-rata 7 hari dan baseline",
               PANEL_NOTES["t1"]):
        show(fig_traffic_main(t), key="t_p1")

    if df_risk is not None:
        ov = weekly_overlap(df_risk, df_trend)
        with panel(2, "Lalu lintas vs biaya dan pengalihan rute",
                   PANEL_NOTES["t2"], sim=True):
            if ov is None:
                st.info("Rentang data risiko dan data lalu lintas tidak beririsan.")
            else:
                w, lo, hi = ov
                st.caption(f"Periode beririsan: {lo:%d/%m/%Y} sampai {hi:%d/%m/%Y}. Minggu pertama dan terakhir bisa tidak penuh. "
                           "Dibaca sebagai pola berdampingan, bukan sebab-akibat.")
                st.markdown("**Kapal per hari** (rata-rata mingguan, data API)")
                show(fig_overlap_traffic(w), key="t_ov1")
                st.markdown("**Porsi transit dialihkan** (% dari transit per minggu)")
                show(fig_overlap_reroute(w), key="t_ov2")
                st.markdown("**Total biaya transit** (USD juta per minggu)")
                show(fig_overlap_cost(w), key="t_ov3")
                rows = overlap_insights(w, lo, hi)
                body = "".join(f'<div class="ins-row"><div class="ins-k">{html.escape(k)}</div>'
                               f'<div class="ins-v">{html.escape(v)}</div></div>' for k, v in rows)
                st.markdown(f'<div class="ins">{body}</div>', unsafe_allow_html=True)
                table_view(w.rename(columns={"minggu": "Minggu", "kapal": "Kapal per hari (rata-rata)",
                                             "baseline": "Baseline", "transits": "Transit", "rer": "Transit dialihkan",
                                             "cost": "Total biaya (USD)", "reroute_pct": "Porsi dialihkan (%)"}),
                           "lalu_lintas_vs_biaya_mingguan.csv")

    with panel(3, "Telaah lebih lanjut", PANEL_NOTES["t3"]):
        has_types = any(c in t.columns and t[c].notna().any()
                        for c in ["n_container", "n_dry_bulk", "n_general_cargo", "n_roro"])
        tabs = st.tabs(["% terhadap baseline", "Komposisi tanker vs kargo"] + (["Tipe kapal kargo"] if has_types else []))
        with tabs[0]:
            if t["pct_of_pre_crisis_baseline"].notna().any():
                st.caption("Di bawah 100% = lebih sepi dari kondisi normal. Baseline = median kapal per hari sebelum awal krisis "
                           "(dihitung di mart dari data yang dimuat).")
                show(fig_baseline_pct(t, thr), key="t_p2")
            else:
                st.info("pre_crisis_baseline_median kosong (NULL) di mart, jadi persentasenya tidak bisa dihitung. Periksa kunci preCrisisBaselineMedian pada payload API.")
        with tabs[1]:
            st.caption("n_total = n_tanker + n_cargo.")
            show(fig_traffic_mix(t), key="t_p3")
        for tab_cargo in tabs[2:]:
          with tab_cargo:
            if has_types:
                st.caption("Rincian n_cargo menurut tipe kapal (hitungan bersarang, tidak dijumlah dengan n_tanker).")
                show(fig_cargo_types(t), key="t_p5")
                names = [("n_container", "Kontainer"), ("n_dry_bulk", "Curah kering"),
                         ("n_general_cargo", "Kargo umum"), ("n_roro", "Ro-Ro")]
                rows = []
                tot = float(sum(t[c].sum() for c, _ in names if t[c].notna().any()))
                for c, nm in names:
                    if t[c].notna().any():
                        rows.append({"Tipe kapal kargo": nm, "Rata-rata per hari": round(float(t[c].mean()), 1),
                                     "Total pada periode": int(t[c].sum()),
                                     "Porsi kargo (%)": round(float(t[c].sum()) / tot * 100, 1) if tot else 0.0})
                table(pd.DataFrame(rows))

    with panel(4, "Periode lalu lintas di bawah ambang",
               PANEL_NOTES["t4"].format(thr=thr)):
        if low_pct is None:
            st.info("MA-7 atau baseline belum tersedia. Muat data API dan segarkan mart tren.")
        elif periods.empty:
            st.success(f"Tidak ada periode di bawah {thr}% baseline. MA-7 terendah {low_pct:.1f}% "
                       f"pada {low_day:%d/%m/%Y}.")
        else:
            table(periods)
    table_view(trend_display(t), "tren_chokepoint.csv", "Lihat tabel lengkap")

    insight_card("Temuan & rekomendasi", traffic_insights(t))
    dictionary([
        {"Indikator": "n_total, n_tanker, n_cargo", "Rumus / aturan": "Hitungan bersarang per hari (n_total = n_tanker + n_cargo)",
         "Sumber": "mart.mv_hormuz_daily_transit_trend"},
        {"Indikator": "MA-7 & baseline", "Rumus / aturan": "Rata-rata 7 hari dan median baseline pra-krisis",
         "Sumber": "mart.mv_hormuz_daily_transit_trend"},
        {"Indikator": "% baseline pra-krisis", "Rumus / aturan": "n_total / pre_crisis_baseline_median x 100 (di bawah 100% = lebih sepi dari normal)",
         "Sumber": "mart.mv_hormuz_daily_transit_trend"},
        {"Indikator": "Tipe kapal kargo", "Rumus / aturan": "n_container, n_dry_bulk, n_general_cargo, n_roro (rincian n_cargo)",
         "Sumber": "mart.mv_hormuz_daily_transit_trend"},
    ])


KPI_GROUPS = [
    ("Biaya & Risiko Transit", ["Total biaya transit", "Rata-rata biaya per transit", "Transit dialihkan", "Total aset berisiko"]),
    ("Paparan Aset & Tujuan", ["Komoditas teratas", "Aset pada tujuan tidak teridentifikasi"]),
    ("Aktivitas Pelabuhan", ["Port calls (terpetakan)", "Estimasi import (AIS)", "Estimasi export (AIS)",
                             "Total port calls", "Cargo calls", "Estimasi volume perdagangan"]),
    ("Lalu Lintas Hormuz", ["Rata-rata kapal per hari", "% baseline pra-krisis", "MA-7 terendah"]),
    ("Tata Kelola Data", ["Objek terverifikasi", "Baris sumber (stg transit)", "Baris ditolak (stg_rejected)"]),
]

GLOSSARY = [
    ("Transit", "Satu pelayaran kapal melewati atau mencoba melewati Selat Hormuz pada data risiko."),
    ("Dialihkan (Rerouted)", "Transit yang rutenya dialihkan sehingga ada penalti, keterlambatan, dan bahan bakar tambahan."),
    ("Tertahan (Blocked/Waiting)", "Kapal yang menunggu atau berlabuh di luar selat dan belum melintas."),
    ("MA-7", "Rata-rata bergerak 7 hari dari jumlah kapal harian. Meredam hari yang kebetulan kosong atau melonjak."),
    ("Baseline pra-krisis", "Median jumlah kapal harian sebelum 1 Maret 2026. Dipakai sebagai pembanding kondisi normal."),
    ("Ambang peringatan", "Batas persen baseline yang diatur lewat slider di halaman Lalu Lintas Hormuz. Hari atau periode di bawahnya ditandai."),
    ("Port call", "Satu kunjungan kapal ke pelabuhan."),
    ("AIS", "Sistem identifikasi otomatis kapal. Estimasi import dan export dari AIS bukan data bea cukai resmi."),
    ("Tujuan Hidden / Global Port", "Tujuan yang disamarkan atau berupa wilayah luas, sehingga tidak bisa dipetakan ke satu pelabuhan."),
    ("stg, cln, dw, mart", "Lapisan database: staging (data mentah), cleansed (sudah dibersihkan), data warehouse (model bintang), "
                           "dan mart (ringkasan siap pakai untuk dashboard)."),
]

LIMITS = [
    ("Data risiko adalah skenario simulasi", "Biaya, penalti, aset berisiko, dan keterlambatan berasal dari dataset skenario, bukan transaksi aktual. "
                                           "Angka menggambarkan data, bukan membuktikan sebab-akibat."),
    ("Keterlambatan tidak bervariasi", "Setiap transit yang dialihkan tercatat 12 hari, dan status lain 0 hari. Variasi antar kapal tidak dapat dianalisis."),
    ("Status pengawalan tidak lengkap", "Hanya tercatat untuk kapal yang lolos. Kapal dialihkan dan tertahan tidak punya status pengawalan, "
                                        "dan sebagian kapal lolos juga kosong."),
    ("Tujuan tidak selalu teridentifikasi", "Tujuan Hidden dan Global Port tidak dapat dipetakan ke pelabuhan, jadi tidak ikut peringkat pelabuhan."),
    ("Baseline pelabuhan berakhir 27/10/2024", "Data aktivitas pelabuhan tidak beririsan dengan data Hormuz 2026. Dipakai sebagai kondisi normal, bukan kondisi krisis."),
    ("Baseline pra-krisis singkat", "Data API mulai 23/11/2025, sehingga baseline pra-krisis dihitung dari sekitar 3 bulan data saja."),
    ("Rincian tipe kapal kargo tidak tersedia", "API riwayat hanya berisi total, tanker, dan kargo. Rincian kontainer, curah kering, kargo umum, dan Ro-Ro tidak ada."),
]


def page_help(df_risk=None, df_trend=None):
    with panel(1, "Cara membaca dashboard", "Hal yang berlaku di semua halaman."):
        st.markdown(
            "- **Filter** ada di bagian atas tiap halaman analitik dan berlaku pada seluruh grafik di halaman itu.\n"
            "- **Simulasi** pada judul panel berarti angkanya berasal dari data skenario simulasi.\n"
            "- **Perbandingan dengan periode sebelumnya** muncul pada kartu bila ada data pada rentang tepat sebelum tanggal awal yang dipilih.\n"
            "- **Lihat tabel data** di bawah grafik menampilkan angka di balik grafik dan bisa diunduh sebagai CSV.\n"
            "- **Muat ulang data** di sidebar hanya membaca ulang database. Penjelasan lengkap ada di panel berikutnya."
        )

    with panel(2, "Tombol Muat ulang data dan ETL", "Dua hal yang sering tertukar."):
        text_table(pd.DataFrame([
            {"Aksi": "Tombol Muat ulang data (sidebar)",
             "Yang terjadi": "Menghapus cache dashboard lalu membaca ulang data dari database. Tidak mengubah isi database.",
             "Kapan dipakai": "Setelah ETL atau refresh mart selesai, supaya angka baru langsung tampil tanpa menunggu cache 5 menit."},
            {"Aksi": "Menjalankan ETL (di terminal)",
             "Yang terjadi": "Mengambil data dari sumber (CSV dan API), membersihkan, memuat ke data warehouse, lalu me-refresh mart.",
             "Kapan dipakai": "Saat data sumber berubah atau ingin memperbarui data warehouse. Contoh: .\\run_etl.ps1 di folder proyek."},
        ]))
        st.markdown(
            "- Menekan **Muat ulang data** **tidak** menjalankan ETL dan **tidak** me-refresh materialized view. "
            "Kalau ETL belum dijalankan, angka tidak akan berubah.\n"
            "- Urutannya: **jalankan ETL, lalu tekan Muat ulang data.**\n"
            "- Waktu ETL terakhir ditampilkan di sidebar pada bagian **Data**."
        )

    with panel(3, "Arti setiap indikator", "Rumus dan catatan untuk kartu ringkasan, dikelompokkan menurut halaman."):
        tabs = st.tabs([g for g, _ in KPI_GROUPS])
        for tab, (group, labels) in zip(tabs, KPI_GROUPS):
            with tab:
                text_table(pd.DataFrame([{"Indikator": l, "Penjelasan": KPI_HELP[l]} for l in labels]))

    with panel(4, "Istilah", "Istilah teknis yang dipakai di dashboard."):
        text_table(pd.DataFrame(GLOSSARY, columns=["Istilah", "Arti"]))

    with panel(5, "Batasan data", "Hal yang perlu diingat saat menafsirkan angka."):
        text_table(pd.DataFrame(LIMITS, columns=["Batasan", "Penjelasan"]))

    with panel(6, "Sumber dan pembaruan data", "Dari mana data berasal dan kapan terakhir diperbarui."):
        etl_ts = load_etl_time()
        text_table(pd.DataFrame([
            {"Sumber": "Daily Port Activity Data and Trade Estimates (Kaggle)", "Dipakai untuk": "Baseline aktivitas pelabuhan",
             "Cakupan": "s.d. 27/10/2024"},
            {"Sumber": "Strait of Hormuz 2026: The Great Decoupling (Kaggle)", "Dipakai untuk": "Biaya, risiko, dan aset per transit (skenario simulasi)",
             "Cakupan": "Mar-Mei 2026"},
            {"Sumber": "API publik lalu lintas Selat Hormuz", "Dipakai untuk": "Jumlah kapal melintas per hari",
             "Cakupan": "Snapshot harian"},
        ]))
        if etl_ts is not None:
            st.caption(f"ETL terakhir berjalan {etl_ts:%d/%m/%Y %H:%M} ({ago_text(etl_ts)}). "
                       f"Dashboard membaca data pada {load_stamp():%d/%m/%Y %H:%M}.")
        else:
            st.caption("Waktu ETL terakhir tidak tercatat di stg.etl_log.")


def page_governance(df_risk, df_trend, df_detail=None):
    rec = load_layer_reconciliation()
    prof = load_stg_profile()
    rejected = load_rejected_count()
    active = int((rec["Status"] == "Aktif").sum())

    kpi_row([
        ("Objek terverifikasi", f"{active}/{len(rec)}", "Tabel dan materialized view aktif", ""),
        ("Baris sumber (stg transit)", "-" if not prof else f"{prof['total']:,.0f}", "stg_transit_risk_raw", "cool"),
        ("Baris ditolak (stg_rejected)", "-" if rejected is None else f"{rejected:,}", "Gagal validasi ETL", "warm"),
    ])
    if prof and prof["total"] > 0:
        strip([("Kelengkapan tujuan", f"{100 - prof['tujuan_tidak_jelas'] / prof['total'] * 100:.1f}%")])

    with panel(1, "Kualitas data sumber (kondisi before)", "Hasil profiling langsung pada staging."):
        if not prof:
            st.info("stg.stg_transit_risk_raw tidak terbaca. Pastikan tabel staging terisi.")
        else:
            n = prof["total"]
            rows = []
            for name, key in [("Tanggal kosong", "date_kosong"), ("Nama kapal kosong", "vessel_kosong"),
                              ("Biaya transit kosong", "biaya_kosong"), ("Nilai negatif (TV-02)", "negatif")]:
                v = int(prof[key])
                rows.append({"Indikator": name, "Hasil": f"{v:,} dari {n:,.0f} baris",
                             "Status": "Lulus" if v == 0 else "Perlu perhatian"})
            v = int(prof["tujuan_tidak_jelas"])
            rows.append({"Indikator": "Tujuan tidak teridentifikasi",
                         "Hasil": f"{v:,} dari {n:,.0f} baris ({v / n * 100:.1f}%)",
                         "Status": "Perlu perhatian (keterbatasan sumber)" if v else "Lulus"})
            table(pd.DataFrame(rows))

    with panel(2, "Validasi nilai: sumber vs mart", "Agregat staging dibandingkan dengan agregat mart yang dipakai dashboard."):
        if not prof:
            st.info("Validasi tidak tersedia tanpa staging.")
        else:
            checks = [
                ("Jumlah transit", prof["total"], float(df_risk["total_transits"].sum())),
                ("Total biaya transit (USD)", prof["cost"], float(df_risk["total_transit_cost_usd"].sum())),
                ("Total penalti reroute (USD)", prof["penalty"], float(df_risk["total_reroute_penalty_usd"].sum())),
                ("Total estimasi kargo (USD)", prof["cargo"], float(df_risk["total_cargo_value_usd"].sum())),
                ("Total aset berisiko (USD)", prof["asset"], float(df_risk["total_asset_at_risk_usd"].sum())),
            ]
            if df_detail is not None:
                checks += [
                    ("Jumlah transit (mart detail)", float(df_risk["total_transits"].sum()), float(df_detail["total_transits"].sum())),
                    ("Total biaya transit (mart detail, USD)", float(df_risk["total_transit_cost_usd"].sum()),
                     float(df_detail["total_transit_cost_usd"].sum())),
                    ("Total aset berisiko (mart detail, USD)", float(df_risk["total_asset_at_risk_usd"].sum()),
                     float(df_detail["total_asset_at_risk_usd"].sum())),
                ]
            out = []
            for name, a, b in checks:
                ok = abs(a - b) <= max(1.0, 1e-6 * abs(a))
                out.append({"Indikator": name, "Staging (sumber)": f"{a:,.0f}", "Mart (dashboard)": f"{b:,.0f}",
                            "Selisih": f"{b - a:,.0f}", "Status": "Cocok" if ok else "Selisih - telusuri"})
            table(pd.DataFrame(out))
            st.caption("Selisih dapat muncul bila baris ditolak ke stg_rejected atau mart memakai filter skenario aktif.")

    with panel(3, "Kesegaran dan kelengkapan data", "Rentang tanggal dan jumlah hari yang terisi pada tiap sumber."):
        stamp = load_stamp()
        table(pd.DataFrame([
            freshness_row("Transit risiko (mart risiko harian)", df_risk["transit_date"]),
            freshness_row("Lalu lintas Hormuz (API harian)", df_trend["transit_date"]),
        ]))
        st.caption(f"Terakhir diambil dari database: {stamp:%d/%m/%Y %H:%M}. Baseline aktivitas pelabuhan berakhir 27/10/2024 "
                   "(batas sumber). Kelengkapan = hari terisi dibagi rentang hari; data risiko tidak wajib terisi setiap hari.")

    with panel(4, "Rekonsiliasi baris antar-lapisan (stg, cln, dw, mart)", "Jumlah baris aktual pada setiap objek."):
        order = {"stg": 0, "cln": 1, "dw": 2, "mart": 3}
        view = rec.assign(_o=rec["Layer"].map(order)).sort_values(["_o", "Objek"]).drop(columns="_o")
        table(view)
        st.download_button("Unduh CSV rekonsiliasi layer", data=view.to_csv(index=False).encode("utf-8"),
                           file_name="bi_dw_001_layer_reconciliation.csv", mime="text/csv", key="dl_layer_rec")

    section("Batasan implementasi")
    st.markdown(
        "- **Simulasi skenario:** dataset risiko Selat Hormuz adalah simulasi multivariat, dipakai sebagai proksi analisis, bukan transaksi aktual.\n"
        "- **Estimasi AIS:** angka import dan export berasal dari estimasi PortWatch, bukan statistik bea cukai.\n"
        "- **Periode tidak beririsan:** aktivitas pelabuhan s.d. 27/10/2024, data Hormuz mulai 2026. Keduanya tidak dibandingkan per tanggal dan tidak ada klaim sebab-akibat.\n"
        "- **Tujuan tidak seragam:** sebagian catatan bertujuan Hidden atau Global Port, sehingga tidak dapat dipetakan ke pelabuhan."
    )
    dictionary([
        {"Indikator": "Rekonsiliasi lapisan", "Rumus / aturan": "COUNT(*) aktual pada objek di schema stg, cln, dw, mart",
         "Sumber": "PostgreSQL (hormuz_dwh)"},
        {"Indikator": "Validasi nilai", "Rumus / aturan": "SUM kolom staging (cast numeric) dibandingkan SUM kolom mart",
         "Sumber": "stg.stg_transit_risk_raw vs mart.mv_hormuz_daily_risk_summary"},
    ])


# ---- Aplikasi ----


PAGE_META = [
    {"eyebrow": "Risiko & biaya", "title": "Biaya & Risiko Transit",
     "desc": "Pantau biaya transit, penalti pengalihan rute, keterlambatan, dan aset berisiko di Selat Hormuz.",
     "note": "Data risiko adalah skenario simulasi, bukan transaksi aktual."},
    {"eyebrow": "Eksposur aset", "title": "Paparan Aset & Tujuan",
     "desc": "Peringkat aset berisiko menurut komoditas dan pelabuhan tujuan. Tujuan tersembunyi dipisahkan, tidak diperingkat.",
     "note": "Data risiko adalah skenario simulasi. Tujuan Hidden dan Global Port tidak dapat dipetakan ke pelabuhan."},
    {"eyebrow": "Baseline pelabuhan", "title": "Aktivitas Pelabuhan",
     "desc": "Aktivitas pelabuhan historis (PortWatch) sebagai baseline kondisi normal, bukan kondisi saat krisis.",
     "note": "Import dan export adalah estimasi AIS, bukan data bea cukai. Periode tidak beririsan dengan data Hormuz 2026."},
    {"eyebrow": "Lalu lintas chokepoint", "title": "Lalu Lintas Selat Hormuz",
     "desc": "Jumlah kapal melintas per hari dibandingkan baseline pra-krisis, untuk menemukan hari yang tidak biasa.",
     "note": "Snapshot harian dari API. Kesamaan waktu dengan insiden bukan bukti sebab-akibat."},
    {"eyebrow": "Tata kelola", "title": "Tata Kelola & Kualitas Data",
     "desc": "Bukti Source, DWH, Dashboard: kualitas sumber, rekonsiliasi nilai, dan rekap baris antar-lapisan.",
     "note": "Halaman ini tidak dipengaruhi filter analitik."},
    {"eyebrow": "Lainnya", "title": "Bantuan",
     "desc": "Cara membaca dashboard, arti setiap indikator, batasan data, dan sumber data.",
     "note": "Halaman ini tidak memakai filter."},
]


def header(idx, badge_label, badge_value, updated=""):
    m = PAGE_META[idx]
    st.markdown(
        html_block(f"""
        <div class="hdr">
          {logo(52)}
          <div>
            <div class="eyebrow">PT Bahari Nusantara &middot; BI-DW-001 &middot; {html.escape(m['eyebrow'])}</div>
            <div class="ttl">{html.escape(m['title'])}</div>
            <div class="desc">{html.escape(m['desc'])}</div>
          </div>
          <div class="badge">{html.escape(badge_label)}<b>{html.escape(badge_value)}</b></div>
        </div>
        <div class="hdr-note">{html.escape(m['note'])}</div>
        """),
        unsafe_allow_html=True,
    )


def sidebar():
    cur = int(st.session_state.get("nav", 0))
    if not 0 <= cur < len(PAGES):
        cur = 0
    st.sidebar.markdown(nav_css(cur), unsafe_allow_html=True)
    st.sidebar.markdown(
        html_block(f'<div class="brand">{logo(46)}<div><div class="nm">PT Bahari Nusantara</div>'
                   f'<div class="sb">Keagenan pelayaran &amp; logistik maritim</div></div></div>'),
        unsafe_allow_html=True,
    )
    st.sidebar.markdown('<div class="sb-h">Menu</div>', unsafe_allow_html=True)
    for i, name in enumerate(PAGES):
        if i == HELP_IDX:
            st.sidebar.markdown('<div class="sb-h">Lainnya</div>', unsafe_allow_html=True)
        if st.sidebar.button(name, key=f"nav_{i}"):
            st.session_state["nav"] = i
            st.rerun()
    st.sidebar.markdown(
        '<div class="sb-h">Fokus pengguna</div>'
        '<div class="role"><b>Direksi &amp; Manajemen Risiko</b><br>Paparan aset dan rute berisiko</div>'
        '<div class="role o"><b>Komersial &amp; Operasi</b><br>Biaya rute, penalti, keterlambatan</div>'
        '<div class="role a"><b>TI &amp; Data</b><br>Integritas stg &rarr; cln &rarr; dw &rarr; mart</div>',
        unsafe_allow_html=True,
    )
    st.sidebar.markdown('<div class="sb-h">Data</div>', unsafe_allow_html=True)
    etl_ts = load_etl_time()
    etl_line = f"ETL terakhir: {etl_ts:%d/%m/%Y %H:%M} ({ago_text(etl_ts)})" if etl_ts is not None else "ETL terakhir: tidak tercatat"
    etl_fail = load_etl_failure()
    fail_html = (f'<br><span class="sb-err">ETL gagal pada {etl_fail:%d/%m/%Y %H:%M}. Cek stg.etl_log.</span>'
                 if etl_fail is not None else "")
    st.sidebar.markdown(
        f'<div class="sb-upd">{html.escape(etl_line)}{fail_html}<br>Dashboard membaca data: {load_stamp():%d/%m/%Y %H:%M}</div>',
        unsafe_allow_html=True,
    )
    if st.sidebar.button("Muat ulang data", key="reload"):
        st.cache_data.clear()
        st.rerun()
    st.sidebar.markdown('<div class="sb-upd">Membaca ulang database. Tidak menjalankan ETL.</div>', unsafe_allow_html=True)
    return PAGES[cur]


def video_background():
    """Video latar area konten dari static/bg.mp4 atau bg.webm; dilewati bila tidak ada."""
    for name, mime in (("bg.mp4", "video/mp4"), ("bg.webm", "video/webm")):
        if os.path.exists(os.path.join(_BASE_DIR, "static", name)):
            break
    else:
        return
    st.markdown(
        html_block(f"""<style>
        html, body {{ background: linear-gradient(155deg, #e9f1fc 0%, #f5f8fc 38%, #fdf4ec 100%); }}
        .stApp, [data-testid="stMain"], [data-testid="stMainBlockContainer"] {{ background: transparent !important; }}
        [data-testid="stAppViewContainer"] {{ position: relative; z-index: 1; }}
        .bgvid {{ position: fixed; inset: 0; z-index: -1; overflow: hidden; pointer-events: none; }}
        .bgvid video {{ width: 100%; height: 100%; object-fit: cover; }}
        .bgvid::after {{ content: ""; position: absolute; inset: 0; background: linear-gradient(155deg,
            rgba(233,241,252,.80) 0%, rgba(245,248,252,.72) 40%, rgba(253,244,236,.80) 100%); }}
        </style>
        <div class="bgvid"><video autoplay muted loop playsinline preload="auto" src="app/static/{name}" type="{mime}"></video></div>"""),
        unsafe_allow_html=True,
    )


def main():
    st.markdown(CSS, unsafe_allow_html=True)
    video_background()
    page = sidebar()
    idx = PAGES.index(page)
    try:
        df_risk, df_dc, df_trend, df_map = load_core()
    except Exception as e:
        log.exception("Gagal memuat data inti dari PostgreSQL")
        header(idx, "Status", "Database tidak terbaca")
        st.error("Dashboard belum dapat membaca database.")
        st.info("Pastikan container database aktif, pengaturan koneksi (DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD) benar, "
                "dan seluruh materialized view di schema mart sudah tersedia. Lalu tekan Muat ulang data.")
        if DEBUG:
            st.exception(e)
        return
    df_detail = load_risk_detail()

    def fmt_date(v):
        return v.strftime("%d/%m/%Y") if pd.notna(v) else "-"

    badges = [
        ("Data transit s.d.", fmt_date(df_risk["transit_date"].max())),
        ("Data transit s.d.", fmt_date(df_risk["transit_date"].max())),
        ("Baseline s.d.", "27/10/2024"),
        ("Snapshot API s.d.", fmt_date(df_trend["transit_date"].max())),
        ("Sumber data", "PostgreSQL"),
        ("Dokumen", "BI-DW-001"),
    ]
    header(idx, *badges[idx])

    try:
        if idx == 0:
            page_risk(df_risk, df_dc, df_detail)
        elif idx == 1:
            page_exposure(df_dc, df_detail)
        elif idx == 2:
            page_ports(df_map)
        elif idx == 3:
            page_traffic(df_trend, df_risk)
        elif idx == 4:
            page_governance(df_risk, df_trend, df_detail)
        else:
            page_help(df_risk, df_trend)
    except Exception as e:
        log.exception("Gagal menampilkan halaman %s", page.strip())
        st.error("Halaman ini belum dapat ditampilkan. Coba ubah filter atau muat ulang data.")
        if DEBUG:
            st.exception(e)


main()