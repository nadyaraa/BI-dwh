"""BI-DW-001 | PT Bahari Nusantara
Dashboard Streamlit: pemantauan risiko Selat Hormuz dan aktivitas pelabuhan.

Alur data: stg -> cln -> dw -> mart -> dashboard. Angka dibaca dari schema mart; halaman Tata Kelola juga membaca stg.
Koneksi database dari .env: DB_USER, DB_PASSWORD, DB_NAME, DB_HOST, DB_PORT, DB_SSLMODE (opsional).
"""

import html
import logging
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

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
UNIDENTIFIED = {"hidden", "hidden/private", "global port", "unknown", "n/a", "-", "nan", "", "tidak teridentifikasi", "tidak teridentifikasi (privat/global)"}
UNID_LABEL = "Tidak teridentifikasi (Privat/Global)"


PAGES = [
    "  Beranda",
    "  Biaya & Risiko Transit",
    "  Paparan Aset & Tujuan",
    "  Aktivitas Pelabuhan",
    "  Lalu Lintas Hormuz",
    "  Tata Kelola Data",
    "  Bantuan",
]
HELP_IDX = 6          # indeks halaman Bantuan
NAV_COLORS = ["#8fd3ff", ORANGE, AQUA, YELLOW, MAGENTA, BLUE_LIGHT, "#cfd8e6"]
# Ikon garis 24x24 untuk mask CSS
NAV_ICONS = [
    "<path d='M3 11l9-8 9 8 M5 9.5V20h14V9.5 M10 20v-6h4v6'/>",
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


def _ship_svg(color=True, extra_class="", waves=True):
    """Ilustrasi kapal kontainer datar. color=False -> siluet putih. waves=False -> tanpa ombak (ombak dibuat terpisah)."""
    pal = ["#f47230", "#00b894", "#f2a600", "#257de0", "#ee7fac", "#0e3d7e"] if color else ["#ffffff"] * 6
    hull, stripe, white = ("#0e3d7e", "#f47230", "#ffffff") if color else ("#ffffff",) * 3
    parts = []
    k = 0
    for row, (x0, x1) in enumerate([(62, 250), (86, 226), (110, 202)]):
        y = 102 - row * 20
        x = x0
        while x + 24 <= x1:
            parts.append(f'<rect x="{x}" y="{y}" width="23" height="19" rx="2" fill="{pal[k % 6]}"/>')
            k += 1
            x += 24
    bridge = (f'<rect x="262" y="84" width="40" height="38" fill="{white}"/><rect x="270" y="68" width="24" height="16" fill="{white}"/>'
              f'<rect x="276" y="52" width="10" height="16" fill="{stripe}"/>'
              + ("".join(f'<rect x="{xx}" y="73" width="5" height="5" fill="#8fbdf3"/>' for xx in (274, 282, 290)) if color else ""))
    wv = ""
    if waves:
        wv = ('<path d="M0 150 q22 -13 45 0 t45 0 t45 0 t45 0 t45 0 t45 0 t45 0 t45 0 t45 0 t45 0 V190 H0z" fill="%s" opacity="%s"/>'
              '<path d="M0 164 q22 -11 45 0 t45 0 t45 0 t45 0 t45 0 t45 0 t45 0 t45 0 t45 0 t45 0 V190 H0z" fill="%s" opacity="%s"/>'
              % (("#1d6fb8", ".55", "#00b894", ".7") if color else ("#ffffff", ".5", "#ffffff", ".8")))
    sun = '<circle cx="300" cy="34" r="22" fill="#ffb347"/>' if color else ""
    vb = "0 0 360 190" if waves else "0 0 360 166"
    return (f'<svg class="{extra_class}" viewBox="{vb}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Ilustrasi kapal kontainer">'
            f'{sun}<g class="shipbob"><path d="M40 122 H320 L298 156 H64 Z" fill="{hull}"/><path d="M46 132 H314 L310 138 H50 Z" fill="{stripe}"/>'
            + "".join(parts) + bridge + "</g>" + wv + "</svg>")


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
.stApp {{ background: linear-gradient(155deg, #e9f1fc 0%, #f5f8fc 38%, #fdf4ec 100%); }}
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
[data-testid="stSidebarHeader"] {{ position: absolute !important; top: 0 !important; right: .6rem !important; left: auto !important; z-index: 5;
                                  height: 0 !important; min-height: 0 !important; padding: 0 !important; margin: 0 !important; width: auto !important; overflow: visible !important; }}
[data-testid="stSidebar"] [data-testid="stElementContainer"] {{ margin-bottom: 0 !important; }}
[data-testid="stSidebarUserContent"] {{ padding-top: 1.1rem !important; margin-top: 0; }}
/* Tombol << : pusatnya = pusat baris brand (padding atas isi 1.1rem + setengah tinggi brand 64px), tinggi kotak tombol tetap */
/* Tombol << : HANYA pembungkusnya yang diposisikan (absolut). Sebelumnya selector yang sama juga mengenai <button> di dalam
   pembungkus, sehingga offset top terhitung dua kali dan ikon turun dari tengah header. */
[data-testid="stSidebarCollapseButton"] {{ position: absolute !important; right: .6rem !important; left: auto !important;
    top: calc(1.1rem + 32px) !important; transform: translateY(-50%) !important; margin: 0 !important; z-index: 6;
    display: flex !important; align-items: center; justify-content: center; height: 2.25rem !important; width: 2.25rem; padding: 0 !important; line-height: 1; }}
[data-testid="stSidebarCollapseButton"] button {{ position: static !important; top: auto !important; right: auto !important; left: auto !important; transform: none !important;
    margin: 0 !important; height: 2.25rem !important; width: 2.25rem; min-height: 0; padding: 0 !important; display: flex; align-items: center; justify-content: center; }}
/* versi Streamlit tanpa pembungkus: tombol langsung anak header */
[data-testid="stSidebarHeader"] > button[kind="headerNoPadding"] {{ position: absolute !important; right: .6rem !important; left: auto !important;
    top: calc(1.1rem + 32px) !important; transform: translateY(-50%) !important; margin: 0 !important; height: 2.25rem !important; width: 2.25rem; padding: 0 !important; z-index: 6; }}
/* brand harus elemen visual pertama di sidebar: sembunyikan elemen apa pun sebelum brand agar posisinya pasti */
[data-testid="stSidebar"] [data-testid="stElementContainer"]:has(~ [data-testid="stElementContainer"] .brand) {{ display: none !important; }}
.brand {{ display: flex; align-items: center; gap: 12px; box-sizing: content-box; height: 64px; padding: 0 2.4rem 14px 0; min-height: 0; }}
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
.hdr .hnote {{ grid-column: 1 / -1; display: flex; align-items: center; gap: 10px; background: rgba(255,255,255,.16); border-radius: 12px; padding: 8px 14px; color: #fff; font-size: .84rem; line-height: 1.45; position: relative; z-index: 1; }}
.hdr .hn-i {{ flex: 0 0 auto; width: 20px; height: 20px; border-radius: 50%; background: #fff; color: #0e3d7e; font-weight: 800; font-size: .75rem; display: inline-flex; align-items: center; justify-content: center; }}
.hdr .deco {{ position: absolute; right: 190px; bottom: 6px; width: clamp(150px, 20vw, 250px); opacity: .22; pointer-events: none; z-index: 0; }}
@media (max-width: 900px) {{ .hdr .deco {{ display: none; }} }}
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
        border-radius: 18px; padding: 16px 18px; box-shadow: 0 6px 18px rgba(14,61,126,.08); }}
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
        text-transform: uppercase; color: {MUTED}; }}
        border: 1px solid transparent; transition: border-color .15s ease, box-shadow .15s ease; }}
        box-shadow: 0 0 0 3px rgba(14,61,126,.12); }}
        border: 1px solid transparent; margin-right: 0; }}
[class*="st-key-reset_"] button {{ border-radius: 999px; border: 1px solid rgba(14,61,126,.25); background: #ffffff; color: {NAVY};
        font-weight: 700; padding: 4px 16px; min-height: 0; transition: background .15s ease, color .15s ease; }}
[class*="st-key-reset_"] button:hover {{ background: {NAVY}; color: #ffffff; border-color: {NAVY}; }}
[class*="st-key-reset_"] button:hover p {{ color: #ffffff; }}
[class*="st-key-ffoot_"] [data-testid="stHorizontalBlock"] {{ gap: .6rem; justify-content: flex-start; align-items: center; }}
[class*="st-key-ffoot_"] [data-testid="stColumn"] {{ flex: 0 0 auto !important; width: auto !important; min-width: 0 !important; }}
.fchip {{ display: inline-block; margin-top: 0; padding: 4px 13px; border-radius: 999px; font-size: .78rem; font-weight: 700;
        background: #eef4fc; color: {MUTED}; }}
.fchip.on {{ background: #fff0e6; color: #a8480f; }}
/* ---------- Halaman pemuatan ---------- */
@keyframes ldFade {{ to {{ opacity: 1; }} }}
@keyframes ldPulse {{ 0%, 100% {{ transform: scale(.92); }} 50% {{ transform: scale(1.07); }} }}
.stApp[data-test-script-state="initial"]::before,
.stApp[data-test-script-state="running"]::before {{
    content: ""; position: fixed; inset: 0; z-index: 999990; pointer-events: none; opacity: 0;
    background: rgba(247,250,254,.90); backdrop-filter: blur(3px); animation: ldFade .2s ease .15s forwards; }}
.stApp[data-test-script-state="initial"]::after,
.stApp[data-test-script-state="running"]::after {{
    content: ""; position: fixed; left: 50%; top: 50%; width: 120px; height: 120px; margin: -60px 0 0 -60px; z-index: 999991;
    pointer-events: none; opacity: 0; background: url("{_LOADER_URI}") center / contain no-repeat;
    animation: ldFade .2s ease .15s forwards, ldPulse 1.4s ease-in-out .35s infinite; }}

/* ---------- Keterbacaan: kartu solid, ukuran fleksibel, jarak konsisten ---------- */
.block-container {{ padding-left: clamp(.8rem, 2.2vw, 3rem); padding-right: clamp(.8rem, 2.2vw, 3rem); }}
.kpi, .ins-v, .hero-t, .ps, .chip, .empty-p, .fchip, .sec {{ overflow-wrap: anywhere; }}
div[data-testid="stVerticalBlockBorderWrapper"] {{ background: #ffffff; }}
div[data-testid="stVerticalBlock"] {{ gap: 1rem; }}
div[data-testid="stExpander"] {{ background: #ffffff; }}
div[data-testid="stExpander"] details > div {{ padding-bottom: .5rem; }}
div[data-testid="stTabs"] {{ margin-bottom: 0; }}
div[data-testid="stPlotlyChart"] {{ margin-bottom: .4rem; }}
div[data-testid="stDownloadButton"] {{ margin-top: 0; }}
.hero-t {{ background: #ffffff; }}
[class*="st-key-panel_"], [class*="st-key-panel_"] > div, div[data-testid="stVerticalBlockBorderWrapper"]:has([class*="st-key-panel_"]) {{
    background: #ffffff !important; border-radius: 18px; }}
[class*="st-key-panel_"] {{ border: 1px solid rgba(14,61,126,.10); box-shadow: 0 6px 22px rgba(14,61,126,.08); padding: 1rem 1.1rem 1.1rem 1.1rem; }}
.hero-k.bad {{ background: linear-gradient(145deg, #8f1d14 0%, #c8321f 58%, #f47230 130%); box-shadow: 0 12px 30px rgba(180,35,24,.30); }}
.hero-k.bad .hl, .hero-k.bad .hd {{ color: #ffe3dc; }}
.kpi {{ height: 150px; padding-right: 18px; background-color: #ffffff; }}
.kpi .ico {{ width: clamp(44px, 4vw, 58px); height: clamp(44px, 4vw, 58px); top: 50%; right: clamp(10px, 1.2vw, 18px); transform: translateY(-50%); border-radius: 50%; }}
.kpi .sub {{ padding-right: clamp(56px, 5vw, 72px); }}
@media (max-width: 1100px) {{ .kpi {{ height: auto; min-height: 150px; }} }}
.kpi .ico svg {{ width: 52%; height: 52%; }}
.kpi .val {{ font-size: clamp(1.05rem, .75rem + .85vw, 1.5rem); white-space: nowrap; }}
.kpi .sub {{ display: block; -webkit-line-clamp: unset; overflow: visible; }}
.kpi.warm .val {{ color: #b4530f; }}
.kpi .ico {{ background: #e8eefa; box-shadow: none; border-radius: 50%; }}
.kpi .ico svg {{ stroke: #0e3d7e; stroke-width: 1.7; }}
.kpi.warm .ico {{ background: #ffe9db; }} .kpi.warm .ico svg {{ stroke: #c4500f; }}
.kpi.cool .ico {{ background: #e3eefc; }} .kpi.cool .ico svg {{ stroke: #1f6fc9; }}
.kpi.good .ico {{ background: #def5ee; }} .kpi.good .ico svg {{ stroke: #0b8a6c; }}
.kpi.bad {{ background: linear-gradient(135deg, #ffffff 0%, #fde8e6 100%); }}
.kpi.bad .ico {{ background: #fde3e0; }} .kpi.bad .ico svg {{ stroke: #c0281c; }}
.kpi.bad .val {{ color: #b42318; }}
.kpi.bad .lbl {{ color: #8a2a1f; }}
.hero-k .hv {{ font-size: clamp(1.7rem, 1.2rem + 1.6vw, 2.5rem); }}
.hero-t .q {{ font-size: clamp(1.1rem, .9rem + .8vw, 1.45rem); }}
.hdr .ttl {{ font-size: clamp(1.2rem, .9rem + 1vw, 1.65rem); }}
.hdr .badge {{ white-space: normal; }}
.sec {{ background: #ffffff; border-radius: 14px; padding: .7rem 1rem; box-shadow: 0 4px 14px rgba(14,61,126,.06); margin: 1.1rem 0 .9rem 0; }}
.stMarkdown h5, [data-testid="stMarkdownContainer"] h5 {{ background: #ffffff; border-radius: 14px; padding: .65rem 1rem; margin: .6rem 0 .4rem 0;
        box-shadow: 0 4px 14px rgba(14,61,126,.06); font-size: 1.02rem; }}
[data-testid="stCaptionContainer"] {{ background: #ffffff; border-radius: 12px; padding: .5rem .85rem; color: #4a4a4a; }}
[data-testid="stCaptionContainer"] p {{ color: #4a4a4a; }}
div[data-testid="stAlert"] {{ background: #ffffff; border-radius: 14px; }}
div[data-testid="stAlert"] > div {{ background: #eef4fc; }}
div[data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]) > div {{ background: #fff3e6; color: #8a3b0a; }}
div[data-testid="stAlert"]:has([data-testid="stAlertContentError"]) > div {{ background: #fde8e6; color: #8a2a1f; }}
.ins {{ border-radius: 16px; padding: .4rem 1.2rem .6rem 1.2rem; margin: 1.1rem 0 1rem 0; box-shadow: 0 6px 20px rgba(14,61,126,.08); }}
.ins-h {{ font-size: 1.1rem; font-weight: 700; color: {INK}; padding: .7rem 0 .5rem 0; border-bottom: 2px solid {GRID}; }}
.ins-row {{ grid-template-columns: minmax(100px, 150px) 1fr; }}
@media (max-width: 700px) {{ .ins-row {{ grid-template-columns: 1fr; gap: 4px; }} }}
.cmp-r {{ grid-template-columns: minmax(110px, 190px) 1fr minmax(64px, 86px); }}
.chip {{ background: #ffffff; }}
.ph .pt {{ font-size: clamp(.9rem, .8rem + .3vw, 1.02rem); }}
.ps {{ color: #4a4a4a; font-size: clamp(.78rem, .72rem + .2vw, .86rem); }}
.fchips {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin: 0; }}
[class*="st-key-ffoot_"] [data-testid="stHorizontalBlock"] {{ align-items: center !important; }}
[class*="st-key-ffoot_"] [data-testid="stColumn"] {{ align-self: center; }}
[class*="st-key-ffoot_"] [data-testid="stColumn"] > div, [class*="st-key-ffoot_"] [data-testid="stMarkdownContainer"],
[class*="st-key-ffoot_"] [data-testid="stElementContainer"] {{ margin: 0 !important; padding: 0 !important; }}
[class*="st-key-ffoot_"] [data-testid="stMarkdownContainer"] p {{ margin: 0; }}
.fchips .fchip {{ margin: 0; }}
.lim {{ margin: .7rem 0 .5rem 0; padding-left: 1.2rem; font-size: .9rem; line-height: 1.6; color: {INK}; }}
.lim li {{ margin-bottom: .45rem; }}
.strip {{ margin: 6px 0 2px 0; }}
[class*="st-key-panel_kpi_"] .strip {{ margin: 0; }}
.knote {{ margin-top: 0 !important; padding-top: .5rem !important; padding-bottom: .55rem; display: flex; align-items: center; gap: 8px; margin-top: .55rem; padding-top: .55rem; border-top: 1px solid #e3ebf5; font-size: .8rem; color: #4a4a4a; line-height: 1.45; }}
.knote .hn-i, .hdr .hn-i {{ flex: 0 0 auto; width: 18px; height: 18px; border-radius: 50%; background: #257de0; color: #fff; font-weight: 800; font-size: .7rem; display: inline-flex; align-items: center; justify-content: center; }}
/* ruang di dasar kotak berisi tabel */
.ttab-w {{ margin: 0; }}
[data-testid="stDataFrame"] {{ margin-bottom: 0; }}
/* penanda saja: tidak memakan ruang */
[data-testid="stElementContainer"]:has(.chkpad):not(:has([data-testid="stHorizontalBlock"], [data-testid="stExpander"])), [data-testid="stElementContainer"]:has(.fwave):not(:has([data-testid="stHorizontalBlock"], [data-testid="stExpander"])) {{ display: none !important; }}
/* checkbox sebaris dengan dropdown di sampingnya: sejajar di dasar baris, tinggi sama dengan kotak dropdown */
[data-testid="stHorizontalBlock"]:has(.chkpad) {{ align-items: flex-end !important; }}
[data-testid="stColumn"]:has(.chkpad) [data-testid="stCheckbox"] {{ min-height: 2.5rem; display: flex; align-items: center; padding-top: 0 !important; }}
div[data-testid="stExpander"] {{ position: relative; }}
/* judul bagian di dalam kartu */
[class*="st-key-panel_"] .sec {{ background: none; box-shadow: none; padding: .1rem 0; margin: 0; }}
/* kartu halaman di beranda */
[class*="st-key-homecard_"] {{ position: relative; background: linear-gradient(135deg, #ffffff 0%, var(--ht) 100%) !important;
    border: 1px solid rgba(14,61,126,.10); border-radius: 18px; box-shadow: 0 6px 18px rgba(14,61,126,.08); transition: transform .15s ease, box-shadow .15s ease; }}
[class*="st-key-homecard_"]::before {{ content: ""; position: absolute; left: 0; top: 16px; bottom: 16px; width: 5px; border-radius: 0 6px 6px 0; background: var(--hc); }}
[class*="st-key-homecard_"]:hover {{ transform: translateY(-3px); box-shadow: 0 14px 28px rgba(14,61,126,.18); }}
.hc {{ position: relative; border-left: none !important; padding: .2rem 62px .2rem .6rem !important; min-height: 4.6rem; }}
.hc-t {{ font-weight: 700; color: var(--hs); font-size: .95rem; line-height: 1.3; }}
.hc-d {{ color: #4a4a4a; font-size: .85rem; line-height: 1.5; margin-top: .35rem; min-height: 3.2em; }}
.hc-i {{ position: absolute; top: 6px; right: 0; width: 46px; height: 46px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
    background: var(--hi); }}
.hc-i svg {{ width: 24px; height: 24px; stroke: var(--hs); }}
/* ombak di dasar sidebar: lapisan latar yang menempel di dasar dan kedua sisi */
[data-testid="stSidebar"], [data-testid="stSidebar"] > div:first-child {{
    background: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 120 84' preserveAspectRatio='none'%3E%3Cpath d='M0 40 q30 -22 60 0 t60 0 V84 H0Z' fill='white' fill-opacity='.08'/%3E%3Cpath d='M0 56 q30 -20 60 0 t60 0 V84 H0Z' fill='white' fill-opacity='.10'/%3E%3Cpath d='M0 70 q30 -14 60 0 t60 0 V84 H0Z' fill='%2300b894' fill-opacity='.20'/%3E%3C/svg%3E") repeat-x left bottom / 120px 84px,
                linear-gradient(185deg, #0e3d7e 0%, #0a2c5e 100%) !important; }}
[data-testid="stSidebarContent"] {{ background: transparent !important; }}
/* Opsi filter yang pasti kosong: baris digelapkan (ditandai skrip) */
[role="option"].opt-nodata {{ background: #d6dce6 !important; color: #4b5563 !important; border: 4px solid transparent !important; background-clip: padding-box !important; box-sizing: border-box !important; border-radius: 13px !important; }}
li[role="option"].opt-nodata:hover, li[role="option"].opt-nodata[aria-selected="true"] {{ background: #c5cdd9 !important; }}
[data-testid="stRadio"] label.opt-nodata {{ background: #d6dce6; color: #4b5563; border-radius: 8px; padding: 2px 8px; }}
.st-key-ndjs, .st-key-ndcss {{ display: none !important; }}
.fscope .nd-sw {{ display: inline-block; background: #d6dce6; color: #374151; border-radius: 5px; padding: 0 6px; font-weight: 700; }}
.fscope {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; font-size: .78rem; color: #5a5a5a; margin: 0 0 .5rem 0; }}
.fship {{ flex: 0 0 auto; width: clamp(64px, 8vw, 96px); }} .fship svg {{ width: 100%; height: auto; display: block; }}
.fwave {{ display: none; }}
[data-testid="stHorizontalBlock"] {{ flex-wrap: wrap; row-gap: 1rem; }}
[data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {{ min-width: min(100%, 210px); }}
[class*="st-key-ffoot_"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {{ min-width: 0; }}
.kpi, .kpi * {{ overflow-wrap: break-word; word-break: normal; }}
.fnote {{ font-size: .78rem; color: #4a4a4a; margin: 4px 0 0 2px; }}
.empty {{ display: flex; gap: 14px; align-items: flex-start; background: #fff3e6; border: 1px solid #f9c9a3; border-left: 6px solid #f47230;
        border-radius: 16px; padding: 1rem 1.2rem; margin: .6rem 0 .4rem 0; }}
.empty-i {{ flex: 0 0 auto; width: 30px; height: 30px; border-radius: 50%; background: #f47230; color: #fff; font-weight: 800;
        display: flex; align-items: center; justify-content: center; }}
.empty-t {{ font-weight: 800; color: #8a3b0a; font-size: 1.02rem; margin-bottom: 4px; }}
.empty-p {{ color: #5a2d0c; font-size: .9rem; line-height: 1.55; margin-top: 4px; }}

/* ---------- Jarak antarkartu seragam ---------- */
.ins, .sec, .hero, .home-hero, .hdr, .empty, .strip, .cmp-leg {{
    margin-top: 0 !important;
    margin-bottom: 0 !important;
}}
.stMarkdown h5, [data-testid="stMarkdownContainer"] h5 {{
    margin: 0 !important;
}}

/* SKALA JARAK (satu mekanisme: gap flex, bukan margin):
   antarblok utama halaman 1.25rem; di dalam kartu/panel/kolom/expander .75rem; kartu KPI & filter diatur khusus di bawah. */
[data-testid="stMain"] [data-testid="stVerticalBlock"] {{ gap: .75rem !important; row-gap: .75rem !important; }}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] {{ gap: 1.25rem !important; row-gap: 1.25rem !important; }}
[data-testid="stMain"] [data-testid="stVerticalBlock"] > * {{ margin-top: 0 !important; margin-bottom: 0 !important; flex-shrink: 0; }}

/* Jarak antar-kolom horizontal (kartu KPI, kartu Beranda, filter) */
[data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"],
[data-testid="stMain"] [data-testid="stHorizontalBlock"] {{
    gap: 1rem !important;
    row-gap: .75rem !important;
    column-gap: 1rem !important;
}}

/* Jarak footer filter (jarak di dalam kartu KPI diatur di blok "Gap expander seragam") */
[class*="st-key-ffoot_"] [data-testid="stHorizontalBlock"] {{
    gap: .75rem !important;
    row-gap: .5rem !important;
    column-gap: .75rem !important;
}}

/* ---------- Gap expander seragam di semua halaman ---------- */
/* AKAR TUMPANG-TINDIH: Streamlit memberi margin-bottom:-1rem pada stMarkdownContainer (diimbangi margin <p>).
   HTML kustom berbasis <div> (.kpi, .strip, .knote, .ins, ...) tidak punya <p> penyeimbang, sehingga elemen
   di bawahnya (expander) naik 1rem dan menimpa kartu. Netralkan margin negatif itu. */
[data-testid="stMarkdownContainer"]:has(> div:last-child, > span:last-child, > style:last-child, > svg:last-child) {{ margin-bottom: 0 !important; }}

/* Expander tidak membawa margin sendiri; jarak antar-elemen datang dari gap induk (lihat SKALA JARAK) */
div[data-testid="stExpander"] {{ margin: 0 !important; flex-shrink: 0; }}

/* Kartu KPI gabungan (baris KPI -> expander rincian -> catatan): jarak antarbagian memakai gap flex
   (tidak bergantung pada struktur pembungkus), margin anak dinolkan agar tidak dobel. */
[data-testid="stMain"] [class*="st-key-panel_kpi_"][class*="st-key-panel_kpi_"],
[data-testid="stMain"] [class*="st-key-panel_kpi_"][class*="st-key-panel_kpi_"] > [data-testid="stVerticalBlock"] {{ gap: .75rem !important; row-gap: .75rem !important; }}
[data-testid="stMain"] [class*="st-key-panel_kpi_"][class*="st-key-panel_kpi_"] > *,
[data-testid="stMain"] [class*="st-key-panel_kpi_"][class*="st-key-panel_kpi_"] > [data-testid="stVerticalBlock"] > * {{ margin-top: 0 !important; margin-bottom: 0 !important; flex-shrink: 0; }}
[class*="st-key-panel_kpi_"] .strip {{ margin: 0 !important; }}
[data-testid="stExpanderDetails"] {{ padding: .9rem 1.1rem !important; }}

/* label widget + keterangan kecil (:small[...]): ukuran font dan tinggi baris sama dengan label */

/* kotak Filter (expander yang berisi .fscope): jarak vertikal mengikuti skala inner .75rem */
[data-testid="stMain"] div[data-testid="stExpander"]:has(.fscope) [data-testid="stVerticalBlock"] {{ gap: .75rem !important; row-gap: .75rem !important; }}
[data-testid="stMain"] div[data-testid="stExpander"]:has(.fscope) [data-testid="stVerticalBlock"] > * {{ margin-top: 0 !important; margin-bottom: 0 !important; }}
[data-testid="stMain"] div[data-testid="stExpander"]:has(.fscope) [data-testid="stHorizontalBlock"] {{ row-gap: .75rem !important; }}
[data-testid="stMain"] div[data-testid="stExpander"]:has(.fscope) [data-testid="stExpanderDetails"] {{ padding: .9rem 1.1rem 1.1rem 1.1rem !important; }}
div[data-testid="stExpander"]:has(.fscope) .fscope {{ margin: 0; }}
div[data-testid="stExpander"]:has(.fscope) {{ background: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 60 16' preserveAspectRatio='none'%3E%3Cpath d='M0 8 q15 -9 30 0 t30 0 V16 H0Z' fill='%2300b894' fill-opacity='.30'/%3E%3Cpath d='M0 11 q15 -8 30 0 t30 0 V16 H0Z' fill='%230e3d7e' fill-opacity='.22'/%3E%3C/svg%3E") repeat-x left bottom / 60px 16px, #ffffff !important; padding-bottom: 0; }}
.obox-h {{ font-weight: 800; color: {NAVY}; letter-spacing: .02em; font-size: .98rem; display: flex; align-items: center; gap: 9px; }}
[class*="st-key-tbox_"] .obox-h {{ font-size: .88rem; color: {NAVY}; }}

/* sidebar: jarak lebih rapat (menu tidak terlalu renggang) */
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {{ gap: .3rem !important; row-gap: .3rem !important; }}
[data-testid="stSidebar"] [class*="st-key-nav_"] button {{ padding-top: 7px !important; padding-bottom: 7px !important; min-height: 0; }}
.sb-h {{ margin: 10px 0 2px 2px; }}
.sb-upd {{ margin: 2px 0 4px 2px; }}
.brand {{ padding-bottom: 6px; }}

/* ===== Desain KPI baru: kartu bersih, aksen warna per nada, ikon berhalo, angka tebal ===== */
.kpi.kpi {{ --t: #0e3d7e; --tl: #e8eefa; --tg: rgba(14,61,126,.30); --v: #191919;
    background: radial-gradient(125% 150% at 100% 0%, var(--tl) 0%, rgba(255,255,255,0) 60%), #ffffff;
    border: 1px solid rgba(14,61,126,.08); border-radius: 20px; padding-left: 24px; overflow: hidden;
    box-shadow: 0 1px 2px rgba(14,61,126,.06), 0 14px 28px -16px var(--tg); }}
.kpi.warm {{ --t: #c4500f; --tl: #ffe9db; --tg: rgba(244,114,48,.45); --v: #b4530f; }}
.kpi.cool {{ --t: #1f6fc9; --tl: #e3eefc; --tg: rgba(37,125,224,.40); --v: #0e3d7e; }}
.kpi.good {{ --t: #0b8a6c; --tl: #def5ee; --tg: rgba(0,184,148,.40); --v: #0a7a5f; }}
.kpi.bad  {{ --t: #b42318; --tl: #fde3e0; --tg: rgba(217,45,32,.40); --v: #b42318; }}
.kpi.gold {{ --t: #8a5a00; --tl: #ffecb8; --tg: rgba(242,166,0,.45); --v: #8a5a00; }}
.kpi.kpi::before {{ left: 0; top: 0; bottom: 0; width: 6px; border-radius: 0; background: linear-gradient(180deg, var(--t) 0%, var(--tl) 100%); }}
.kpi.kpi::after {{ content: ""; position: absolute; right: -34px; bottom: -44px; width: 130px; height: 130px; border-radius: 50%;
    background: var(--tl); opacity: .6; pointer-events: none; z-index: 0; }}
.kpi.kpi .lbl, .kpi.kpi .val, .kpi.kpi .sub {{ position: relative; z-index: 1; }}
.kpi.kpi .lbl {{ font-size: .7rem; font-weight: 700; letter-spacing: .07em; text-transform: uppercase; color: var(--t); }}
.kpi.kpi .val {{ font-weight: 800; letter-spacing: -.01em; font-variant-numeric: tabular-nums; color: var(--v); margin-top: 6px; }}
.kpi.kpi .sub {{ margin-top: 8px; color: #5f6b7a; font-size: .78rem; line-height: 1.35; }}
.kpi.kpi .ico {{ z-index: 1; background: #ffffff; box-shadow: 0 0 0 6px var(--tl), 0 10px 20px -8px var(--tg); }}
.kpi.kpi .ico svg {{ stroke: var(--t); }}

/* ikon hanya di expander Filter; expander tabel data dan Kamus tanpa ikon */
div[data-testid="stExpander"]:not(:has(.fscope)) summary p::before {{ display: none !important; }}

/* Sembunyikan hanya pembungkus <style> yang memang tidak punya konten visual */
[data-testid="stElementContainer"]:has([data-testid="stMarkdownContainer"] > style:only-child) {{
    display: none !important;
}}

/* ---------- Tampilan: beranda dan aksen ---------- */
.home-hero {{ position: relative; overflow: hidden; display: grid; grid-template-columns: .95fr 1.05fr; gap: 10px; align-items: center;
    background: linear-gradient(120deg, #0e3d7e 0%, #0d6aa0 55%, #00b894 125%); border-radius: 24px; padding: clamp(18px, 3vw, 34px);
    margin: .4rem 0 1.1rem 0; box-shadow: 0 14px 34px rgba(14,61,126,.28); }}
.home-hero::before {{ content: ""; position: absolute; right: -60px; top: -80px; width: 280px; height: 280px; border-radius: 50%; background: rgba(255,255,255,.07); }}
.hh-t {{ position: relative; z-index: 1; }}
.hh-e {{ display: inline-block; background: rgba(255,255,255,.18); color: #fff; font-size: .78rem; font-weight: 700; letter-spacing: .06em;
    text-transform: uppercase; border-radius: 999px; padding: 4px 12px; }}
.hh-q {{ color: #fff; font-weight: 800; line-height: 1.25; letter-spacing: -.01em; margin: 12px 0 10px 0; font-size: clamp(1.3rem, 1rem + 1.4vw, 2.05rem); }}
.hh-p {{ color: #dcecff; font-size: clamp(.9rem, .85rem + .2vw, 1rem); line-height: 1.6; max-width: 56ch; }}
.hh-c {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px; }}
.hh-c span {{ background: rgba(255,255,255,.16); color: #fff; border-radius: 999px; padding: 4px 12px; font-size: .78rem; font-weight: 600; }}
.hh-c span.w {{ background: #fff0e6; color: #a8480f; }}
.hh-i {{ position: relative; z-index: 1; align-self: end; margin-bottom: -4px; }}
.hh-i svg {{ width: 108%; margin-left: -4%; animation: shipbob 4.5s ease-in-out infinite; }}
.hh-w {{ position: absolute; left: 0; right: 0; bottom: 0; pointer-events: none; background-repeat: repeat-x; background-position: left bottom; }}
.hh-w.w1 {{ z-index: 0; height: 58px; background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 120 40' preserveAspectRatio='none'%3E%3Cpath d='M0 20 q30 -18 60 0 t60 0 V40 H0Z' fill='white'/%3E%3C/svg%3E"); background-size: 120px 58px; opacity: .10; animation: drift 9s linear infinite; }}
.hh-w.w2 {{ z-index: 2; height: 40px; background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 120 40' preserveAspectRatio='none'%3E%3Cpath d='M0 22 q30 -16 60 0 t60 0 V40 H0Z' fill='%2300e0b8'/%3E%3C/svg%3E"); background-size: 120px 40px; opacity: .13; animation: drift 6s linear infinite reverse; }}
@keyframes drift {{ from {{ background-position-x: 0; }} to {{ background-position-x: -120px; }} }}
@keyframes shipbob {{ 0%, 100% {{ transform: translateY(0); }} 50% {{ transform: translateY(-3px); }} }}
@media (prefers-reduced-motion: reduce) {{ .hh-w, .hh-i svg {{ animation: none; }} }}
.hh-i svg {{ width: 100%; height: auto; display: block; }}
@media (max-width: 900px) {{ .home-hero {{ grid-template-columns: 1fr; }} .hh-i {{ max-width: 420px; }} }}
.hc {{ border-left: 6px solid var(--hc); padding: .2rem 0 .2rem .8rem; min-height: 4.6rem; }}
.hc-t {{ font-weight: 800; color: {INK}; font-size: 1.02rem; }}
.hc-d {{ color: #4a4a4a; font-size: .88rem; line-height: 1.5; margin-top: 4px; }}
[class*="st-key-homecard_"] button {{ border-radius: 999px; border: none; color: #fff; font-weight: 700; padding: .35rem 1.1rem; margin-left: .5rem; }}
[class*="st-key-homecard_"] button p {{ color: #fff; font-weight: 700; }}
[class*="st-key-homecard_"] button:hover {{ filter: brightness(1.08); color: #fff; }}
.gsw {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; padding: .8rem 0 .5rem 0; }}
.gs {{ display: flex; gap: 12px; align-items: flex-start; }}
.gs-n {{ flex: 0 0 auto; width: 30px; height: 30px; border-radius: 50%; background: {NAVY}; color: #fff; font-weight: 800; display: flex; align-items: center; justify-content: center; }}
.gs-t {{ font-weight: 700; color: {INK}; font-size: .95rem; }}
.gs-d {{ color: #4a4a4a; font-size: .85rem; line-height: 1.5; margin-top: 2px; }}
.kpi::before {{ content: ""; position: absolute; left: 0; top: 16px; bottom: 16px; width: 5px; border-radius: 0 6px 6px 0; background: #0e3d7e; }}
.kpi.warm::before {{ background: #f47230; }} .kpi.cool::before {{ background: #257de0; }}
.kpi.good::before {{ background: #00b894; }} .kpi.bad::before {{ background: #d92d20; }}
.kpi.gold {{ background: linear-gradient(135deg, #ffffff 0%, #fff4d6 100%); }} .kpi.gold::before {{ background: #f2a600; }}
.kpi.gold .ico {{ background: #ffecb8; }} .kpi.gold .ico svg {{ stroke: #9a6500; }} .kpi.gold .val {{ color: #8a5a00; }} .kpi.gold .lbl {{ color: #7a5200; }}
[data-testid="stHorizontalBlock"]:has(.kpi) > [data-testid="stColumn"] > div,
[data-testid="stHorizontalBlock"]:has(.kpi) [data-testid="stElementContainer"],
[data-testid="stHorizontalBlock"]:has(.kpi) [data-testid="stMarkdownContainer"] {{ height: 100%; }}

.sec h2::before {{ content: ""; display: inline-block; width: 10px; height: 10px; border-radius: 50%; background: #00b894; margin-right: 9px; vertical-align: 1px; }}
.stMarkdown h5, [data-testid="stMarkdownContainer"] h5 {{ border-left: 6px solid #00b894; }}
.ins-h {{ border-bottom: 3px solid #cfeee6; }}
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
    "total_trade_volume": "Perkiraan volume perdagangan", "is_hormuz_mapped_port": "Terpetakan ke tujuan Hormuz",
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
    for k in ("DB_USER", "DB_PASSWORD", "DB_NAME", "DB_HOST", "DB_PORT", "DB_SSLMODE"):
        if k not in os.environ and k in st.secrets:
            os.environ[k] = str(st.secrets[k])
    user = os.getenv("DB_USER", "postgres")
    password = os.getenv("DB_PASSWORD", "")
    dbname = os.getenv("DB_NAME", "hormuz_dwh")
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "5433")
    # URL.create meng-encode karakter khusus di password (@ # / : dll.); f-string biasa akan merusak URL koneksi
    url = URL.create("postgresql+psycopg2", username=user, password=password, host=host, port=int(port), database=dbname)
    return create_engine(
        url,
        pool_pre_ping=True,
        # DB_SSLMODE=require untuk database hosting
        connect_args={"sslmode": os.getenv("DB_SSLMODE", "prefer")},
    )


# Data hanya berubah setelah ETL (biasanya harian), jadi cache dipertahankan 1 jam. Tombol "Muat ulang data" tetap memaksa baca ulang.
CACHE_TTL = 3600

# Query statis yang dibutuhkan setiap kali dashboard dibuka
Q_CORE = [
    "SELECT * FROM mart.mv_hormuz_daily_risk_summary",
    "SELECT * FROM mart.mv_hormuz_destination_commodity_risk",
    "SELECT * FROM mart.mv_hormuz_daily_transit_trend",
    "SELECT * FROM mart.mv_hormuz_mapped_ports_summary",
]
Q_DETAIL = "SELECT * FROM mart.mv_hormuz_risk_detail"
Q_PORTS_ALL = "SELECT * FROM mart.mv_port_activity_monthly WHERE year_num = ANY(ARRAY[2019,2020,2021,2022,2023,2024])"
Q_ETL_TIME = "SELECT (now()::timestamp - MAX(logged_at)) AS umur FROM stg.etl_log WHERE status = 'OK'"
Q_ETL_FAIL = (
    "SELECT (now()::timestamp - MAX(logged_at)) AS umur FROM stg.etl_log "
    "WHERE status = 'FAILED' AND logged_at > COALESCE((SELECT MAX(logged_at) FROM stg.etl_log WHERE status = 'OK'), TIMESTAMP 'epoch')"
)

_PREFETCH = {}            # query -> DataFrame hasil unduhan paralel, dipakai sekali oleh read_sql
_PREFETCH_LOCK = threading.Lock()
_PREFETCH_AT = [0.0]


def read_sql(query, params=None):
    if params is None:
        with _PREFETCH_LOCK:
            hit = _PREFETCH.pop(query, None)
        if hit is not None:
            return hit
    t0 = time.perf_counter()
    df = pd.read_sql(text(query), get_engine(), params=params)
    dt = time.perf_counter() - t0
    if dt > 1.0:
        log.info("Query lambat (%.1f dtk): %s", dt, " ".join(query.split())[:100])
    return df


def prefetch_cold():
    """Hanya prefetch 4 ringkasan inti agar Beranda langsung tampil cepat."""
    now = time.time()
    with _PREFETCH_LOCK:
        if now - _PREFETCH_AT[0] < CACHE_TTL:
            return
        _PREFETCH_AT[0] = now
    queries = [*Q_CORE, Q_ETL_TIME, Q_ETL_FAIL]
    try:
        engine = get_engine()
    except Exception:
        return

    def one(q):
        try:
            return q, pd.read_sql(text(q), engine)
        except Exception:
            return q, None

    try:
        with ThreadPoolExecutor(max_workers=4) as ex:
            for q, df in ex.map(one, queries):
                if df is not None:
                    with _PREFETCH_LOCK:
                        _PREFETCH[q] = df
    except Exception:
        log.warning("Prefetch paralel gagal; memakai query berurutan", exc_info=True)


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


def _merge_unid(df):
    """Hidden, Hidden/Private, Global Port, dll. digabung menjadi satu kategori tujuan."""
    if "destination_clean" in df.columns:
        d = df["destination_clean"].astype(str).str.strip()
        df["destination_clean"] = d.where(~d.str.lower().isin(UNIDENTIFIED), UNID_LABEL)
    return df


def prep_risk(df):
    df = _merge_unid(df.copy())
    df["transit_date"] = pd.to_datetime(df.get("transit_date"), errors="coerce")
    df = num_cols(df, RISK_NUM)
    df["is_rerouted"] = df["is_rerouted"].map(to_bool) if "is_rerouted" in df.columns else False
    if "transit_status_group" not in df.columns:
        df["transit_status_group"] = "Semua"
    df["delay_days"] = df["avg_days_delayed"] * df["total_transits"]
    df["premium_wsum"] = df["avg_premium_delta_pct"] * df["total_transits"]
    return df


def prep_dc(df):
    df = _merge_unid(df.copy())
    df = num_cols(df, DC_NUM)
    for c in ["destination_clean", "commodity_clean", "transit_status_group"]:
        if c not in df.columns:
            df[c] = "Tidak diketahui"
    return df


def prep_trend(df):
    df = df.copy()
    df["transit_date"] = pd.to_datetime(df.get("transit_date"), errors="coerce")
    df = num_cols(df, TREND_NUM, fill=None)
    # Bila kolom persentase kosong, hitung dari n_total / median kondisi normal sebelum krisis
    if df["pct_of_pre_crisis_baseline"].isna().all():
        base = df["pre_crisis_baseline_median"]
        if base.isna().all():
            base = df["baseline_median"]
        df["pct_of_pre_crisis_baseline"] = (df["n_total"] / base.where(base > 0) * 100).round(2)
    return df.sort_values("transit_date").reset_index(drop=True)


@st.cache_data(ttl=CACHE_TTL, show_spinner="Memuat data...")
def load_core():
    risk = prep_risk(read_sql(Q_CORE[0]))
    dc = prep_dc(read_sql(Q_CORE[1]))
    trend = prep_trend(read_sql(Q_CORE[2]))
    mapped = num_cols(read_sql(Q_CORE[3]), MAP_NUM)
    return risk, dc, trend, mapped


@st.cache_data(ttl=CACHE_TTL)
def load_stamp():
    """Waktu dashboard terakhir membaca database."""
    return pd.Timestamp.now()


@st.cache_data(ttl=CACHE_TTL)
def load_etl_time():
    """Waktu ETL terakhir dari stg.etl_log (None bila belum ada log)."""
    try:
        r = read_sql(Q_ETL_TIME)
        umur = r.iloc[0]["umur"]
        if pd.isna(umur):
            return None
        return pd.Timestamp.now() - pd.Timedelta(umur)
    except Exception:
        log.warning("Waktu ETL tidak terbaca dari stg.etl_log", exc_info=True)
        return None


@st.cache_data(ttl=CACHE_TTL)
def load_etl_failure():
    """Waktu kegagalan ETL bila ada catatan FAILED yang lebih baru dari catatan OK terakhir; selain itu None."""
    try:
        r = read_sql(Q_ETL_FAIL)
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


@st.cache_data(ttl=CACHE_TTL)
def load_risk_detail():
    """None bila mart belum dibuat."""
    try:
        df = prep_risk(read_sql(Q_DETAIL))
    except Exception:
        log.warning("mart.mv_hormuz_risk_detail tidak terbaca; memakai mart ringkasan", exc_info=True)
        return None
    needed = {"commodity_clean", "destination_clean"}
    return df if needed.issubset(df.columns) and not df.empty else None


@st.cache_data(ttl=CACHE_TTL)
def load_monthly_ports(years):
    if not years:
        return pd.DataFrame()
    if set(int(y) for y in years) == {2019, 2020, 2021, 2022, 2023, 2024}:
        df = read_sql(Q_PORTS_ALL)
    else:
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


@st.cache_data(ttl=CACHE_TTL)
def load_layer_reconciliation():
    with get_engine().connect() as conn:
        meta = conn.execute(
            text(
                """
                SELECT n.nspname AS s, c.relname AS r
                FROM pg_catalog.pg_class c
                JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname IN ('stg','cln','dw','mart') AND c.relkind IN ('r','p','v','m')
                """
            )
        ).fetchall()
        existing = {(row.s, row.r) for row in meta}
        active_targets = [(s, r) for s, r, _ in LAYER_TARGETS if (s, r) in existing]
        counts = {}
        if active_targets:
            union_sql = " UNION ALL ".join(
                f"SELECT '{s}' AS s, '{r}' AS r, COUNT(*) AS n FROM \"{s}\".\"{r}\""
                for s, r in active_targets
            )
            for row in conn.execute(text(union_sql)).fetchall():
                counts[(row.s, row.r)] = int(row.n or 0)

    rows = []
    for schema_name, rel_name, desc in LAYER_TARGETS:
        ok = (schema_name, rel_name) in existing
        rows.append(
            {
                "Layer": schema_name,
                "Objek": rel_name,
                "Keterangan": desc,
                "Jumlah baris": counts.get((schema_name, rel_name)) if ok else None,
                "Status": "Aktif" if ok else "Tidak ditemukan",
            }
        )
    return pd.DataFrame(rows)


@st.cache_data(ttl=CACHE_TTL)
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


@st.cache_data(ttl=CACHE_TTL)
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
         "komoditas dengan aset berisiko terbesar."),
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
         f"{unid_asset:.1f}% aset berisiko tercatat pada tujuan tidak teridentifikasi (tujuan disamarkan atau tidak jelas), "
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
            "Titik tersepi (rata-rata mingguan) (% dari biasanya)": round(float(g["pct7"].min()), 1),
            "Rata-rata 7 hari (% dari biasanya)": round(float(g["pct7"].mean()), 1),
        })
    out = pd.DataFrame(rows)
    if not out.empty:
        out = out.sort_values(["Lama (hari)", "Titik tersepi (rata-rata mingguan) (% dari biasanya)"], ascending=[False, True]).head(5)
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
             "n_roro": "Ro-Ro", "ma7": "Rata-rata 7 hari", "pre_crisis_baseline_median": "Kondisi normal (sebelum krisis)",
             "pct_of_pre_crisis_baseline": "% dari biasanya"}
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
                     f"Pada {last['transit_date']:%d/%m/%Y} lalu lintas berada di {pct:.1f}% dari jumlah biasanya sebelum krisis "
                     f"(rata-rata {t['n_total'].mean():.1f} kapal/hari pada periode terpilih)."))
    else:
        rows.append(("Apa yang terjadi",
                     f"Rata-rata {t['n_total'].mean():.1f} kapal/hari pada periode terpilih."))
    _, low_pct, low_day = low_periods(t, 50)
    if low_pct is not None:
        rows.append(("Titik terendah",
                     f"Rata-rata 7 hari paling rendah pada {low_day:%d/%m/%Y}: {low_pct:.1f}% dari jumlah biasanya sebelum krisis."))
    rows.append(("Mengapa terjadi",
                 "Tidak dapat disimpulkan dari data ini. Periksa laporan insiden (/api/incidents) pada tanggal "
                 "tersebut; kesamaan waktu bukan bukti sebab-akibat."))
    rows.append(("Rekomendasi",
                 "Operasi: tetapkan batas peringatan (misalnya rata-rata 7 hari di bawah 50% dari biasanya) dan tinjau jadwal "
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
                 "Tandai minggu ketika lalu lintas turun dan pengalihan naik bersamaan, lalu telaah minggu itu di halaman Biaya & Risiko Transit "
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
    "Transit dialihkan": "Jumlah transit yang rutenya dialihkan. Persentase = transit dialihkan dibagi seluruh transit pada filter aktif.",
    "Total aset berisiko": "Jumlah nilai lambung kapal dan nilai kargo pada transit yang dipilih (total_asset_value_at_risk_usd). Ini nilai paparan skenario, bukan kerugian yang terjadi.",
    "Komoditas teratas": "Komoditas dengan aset berisiko terbesar pada filter aktif. Persentase = porsinya terhadap total aset berisiko.",
    "Aset pada tujuan tidak teridentifikasi": "Porsi aset berisiko pada transit yang tujuannya disamarkan (Hidden, Global Port) atau tidak jelas, sehingga tidak bisa dipetakan ke pelabuhan tertentu.",
    "Kunjungan kapal (terpetakan)": "Jumlah kunjungan kapal pada pelabuhan yang terpetakan ke tujuan transit Hormuz. Data riwayat, berakhir 27/10/2024.",
    "Perkiraan impor (sinyal kapal)": "Estimasi volume impor pelabuhan terpetakan dari sinyal kapal (AIS). Bukan data resmi bea cukai.",
    "Perkiraan ekspor (sinyal kapal)": "Estimasi volume ekspor pelabuhan terpetakan dari sinyal kapal (AIS). Bukan data resmi bea cukai.",
    "Total kunjungan kapal": "Jumlah kunjungan kapal semua jenis pada pelabuhan dan periode yang dipilih.",
    "Kunjungan kapal kargo": "Jumlah kunjungan kapal kargo (kontainer, curah kering, kargo umum, Ro-Ro) pada pelabuhan dan periode yang dipilih.",
    "Perkiraan volume perdagangan": "Estimasi impor ditambah ekspor dari sinyal kapal (AIS) pada pelabuhan dan periode yang dipilih. Bukan data resmi bea cukai.",
    "Rata-rata kapal per hari": "Rata-rata jumlah kapal yang melintasi Selat Hormuz per hari pada rentang tanggal yang dipilih (data API).",
    "Aktivitas lintasan kapal": "Jumlah kapal pada hari terakhir dibagi median jumlah kapal harian sebelum 1 Maret 2026, dikali 100. Di bawah 100% berarti lebih sepi dari kondisi normal.",
    "Titik tersepi (rata-rata mingguan)": "Nilai terendah rata-rata bergerak 7 hari, dinyatakan sebagai persen dari kondisi normal sebelum krisis. Menunjukkan titik paling sepi, bukan satu hari yang kebetulan kosong.",
    "Tabel data yang aktif": "Jumlah tabel dan ringkasan data yang ada dan terbaca, dibanding daftar yang diharapkan.",
    "Jumlah data mentah": "Jumlah baris data transit yang dibaca dari file sumber (CSV) sebelum dibersihkan.",
    "Data yang ditolak": "Jumlah baris yang tidak lolos pemeriksaan kualitas saat pemrosesan data dan dipisahkan. Angka 0 berarti tidak ada yang ditolak.",
}


KPI_ICONS = {
    "": "<path d='M12 3v18M16.5 7.5c0-1.7-2-3-4.5-3S7.5 5.8 7.5 7.5 9.5 10.2 12 10.8s4.5 1.5 4.5 3.2-2 3-4.5 3-4.5-1.3-4.5-3'/>",
    "warm": "<path d='M4 6h9a4 4 0 0 1 0 8H8a3 3 0 0 0 0 6h12M17 17l3 3-3 3' transform='translate(0 -2)'/>",
    "cool": "<path d='M5 20V11M12 20V4M19 20v-6'/>",
    "good": "<path d='M5 12.5l4.5 4.5L19 7.5'/>",
}


KPI_LABEL_ICONS = {
    "Total biaya transit": "<circle cx='12' cy='12' r='9'/><path d='M14.6 9.2c-.5-1-1.5-1.5-2.7-1.5-1.6 0-2.8.8-2.8 2s1.1 1.7 2.9 2.1c1.8.4 2.9.9 2.9 2.1s-1.2 2-2.9 2c-1.3 0-2.4-.6-2.9-1.6 M12 5.8v1.9 M12 16.6v1.8'/>",
    "Rata-rata biaya per transit": "<path d='M4 20h16 M7 20v-6 M12 20V9 M17 20V5'/>",
    "Transit dialihkan": "<circle cx='5' cy='19' r='2'/><circle cx='19' cy='5' r='2'/><path d='M7 19h6a3.5 3.5 0 0 0 0-7h-2a3.5 3.5 0 0 1 0-7h6'/>",
    "Penalti pengalihan rute": "<rect x='2.5' y='6' width='19' height='12' rx='2'/><circle cx='12' cy='12' r='2.6'/><path d='M6 9.5v.01 M18 14.5v.01'/>",
    "Total aset berisiko": "<path d='M12 3l8 3v6c0 4.5-3.2 7.8-8 9-4.8-1.2-8-4.5-8-9V6z M12 8.5v4.2 M12 15.6v.01'/>",
    "Komoditas teratas": "<path d='M12 3c3.6 4.6 6 7.6 6 11a6 6 0 0 1-12 0c0-3.4 2.4-6.4 6-11z M9.5 14.5a2.6 2.6 0 0 0 2.5 2.5'/>",
    "Aset pada tujuan tidak teridentifikasi": "<path d='M12 21s-7-6-7-11a7 7 0 0 1 14 0c0 5-7 11-7 11z M10.2 8.9a1.9 1.9 0 1 1 2.6 1.8c-.6.3-.8.7-.8 1.3 M12 14.2v.01'/>",
    "Kunjungan kapal (terpetakan)": "<circle cx='12' cy='5' r='2'/><path d='M12 7v14 M8.5 10.5h7 M5 13c0 4.4 3.1 8 7 8s7-3.6 7-8 M5 13l-2.2 2.2 M5 13l2.2 2.2 M19 13l-2.2 2.2 M19 13l2.2 2.2'/>",
    "Total kunjungan kapal": "<circle cx='12' cy='5' r='2'/><path d='M12 7v14 M8.5 10.5h7 M5 13c0 4.4 3.1 8 7 8s7-3.6 7-8 M5 13l-2.2 2.2 M5 13l2.2 2.2 M19 13l-2.2 2.2 M19 13l2.2 2.2'/>",
    "Kunjungan kapal kargo": "<path d='M3 7l9-4 9 4v10l-9 4-9-4z M3 7l9 4 9-4 M12 11v10'/>",
    "Perkiraan impor (sinyal kapal)": "<path d='M12 3v12 M7 10l5 5 5-5 M4 20h16'/>",
    "Perkiraan ekspor (sinyal kapal)": "<path d='M12 17V5 M7 10l5-5 5 5 M4 20h16'/>",
    "Perkiraan volume perdagangan": "<path d='M17 3l4 4-4 4 M21 7H8 M7 21l-4-4 4-4 M3 17h13'/>",
    "Rata-rata kapal per hari": "<path d='M2.5 15h19l-2.3 5H4.8z M5.5 15v-3.5h13V15 M8 11.5v-3h5v3 M15.5 11.5v-2h2.5v2'/>",
    "Aktivitas lintasan kapal": "<path d='M3.5 18a8.5 8.5 0 0 1 17 0 M5.6 12.4l1.5 1.1 M9 8.9l.9 1.7 M15 8.9l-.9 1.7 M18.4 12.4l-1.5 1.1 M12 18l3.6-4.6'/><circle cx='12' cy='18' r='1.4'/>",
    "Titik tersepi (rata-rata mingguan)": "<path d='M3 6l6 6 4-4 8 8 M15 16h6v-6'/>",
    "Tabel data yang aktif": "<path d='M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3z M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6 M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3'/>",
    "Jumlah data mentah": "<path d='M6 3h9l4 4v14H6z M14 3v5h5 M9 13h7 M9 17h7'/>",
    "Data yang ditolak": "<path d='M6 3h9l4 4v14H6z M14 3v5h5 M9.5 12.5l5 5 M14.5 12.5l-5 5'/>",
}


def kpi(col, label, value, sub="", tone=""):
    icon = (f'<span class="ico"><svg viewBox="0 0 24 24">'
            f'{KPI_LABEL_ICONS.get(label, KPI_ICONS.get(tone, KPI_ICONS[""]))}</svg></span>')
    col.markdown(
        f'<div class="kpi {tone}">{icon}<div class="lbl">{html.escape(label)}</div>'
        f'<div class="val">{html.escape(str(value))}</div><div class="sub">{html.escape(sub)}</div></div>',
        unsafe_allow_html=True,
    )


def hero(label, value, pill, detail, question, accent, answer, chips, tone=""):
    """Kartu pembuka halaman. chips: daftar (teks, peringatan)."""
    chip_html = "".join(f'<span class="{"w" if warn else ""}">{html.escape(t)}</span>' for t, warn in chips)
    import re
    q = html.escape(question).replace(html.escape(accent), f"<em>{html.escape(accent)}</em>", 1) if accent else html.escape(question)
    ans = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(answer))
    st.markdown(html_block(f"""
        <div class="hero">
          <div class="hero-k {tone}"><div class="hl">{html.escape(label)}</div><div class="hv">{html.escape(value)}</div>
            <div class="hp">{html.escape(pill)}</div><div class="hd">{html.escape(detail)}</div></div>
          <div class="hero-t"><div class="q">{q}</div><div class="a">{ans}</div>
            <div class="c">{chip_html}</div></div>
        </div>"""), unsafe_allow_html=True)


PAGE_NOTE = [""]


def _knote():
    if PAGE_NOTE[0]:
        st.markdown(f'<div class="knote"><span class="hn-i">i</span>{html.escape(PAGE_NOTE[0])}</div>', unsafe_allow_html=True)


_BOX_SEQ = [0]


def open_box(label, kind="fbox", border=True):
    """Pengganti expander: kotak yang selalu terbuka dengan judul. Pakai: with open_box(...): ..."""
    _BOX_SEQ[0] += 1
    key = f"{kind}_{_BOX_SEQ[0]}"
    box = st.container(border=border, key=key) if NEW_API else st.container(border=border)
    with box:
        st.markdown(f'<div class="obox-h">{html.escape(label)}</div>', unsafe_allow_html=True)
    return box


def kpi_row(items, wrap=True, title=None, pills=None, pills_label="Lihat rincian", pills_inline=False):
    """items: daftar (label, nilai, keterangan, tone). Satu kartu solid berisi judul (opsional), KPI,
    dan catatan halaman. Parameter pills diabaikan (pill rincian sudah dihapus)."""
    _PANEL_SEQ[0] += 1
    box = (st.container(border=True, key=f"panel_kpi_{_PANEL_SEQ[0]}") if NEW_API else st.container(border=True)) if wrap else st.container()
    with box:
        if title:
            section(title)
        cols = st.columns(len(items))
        for col, (label, value, sub, tone) in zip(cols, items):
            kpi(col, label, value, sub, tone)
        _knote()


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
    "e3": "Aset berisiko pada tiap pasangan komoditas dan tujuan. Cara baca: lihat keterangan di tiap tab. Catatan: tujuan yang disamarkan atau tidak jelas digabung menjadi 'Tidak teridentifikasi (Privat/Global)'.",
    "e4": "Aset berisiko menurut bendera kapal atau benua. Cara baca: label batang = USD juta (persen dari total). Catatan: mengikuti filter di atas.",
    "p1": "Pelabuhan di dataset yang berhasil dipetakan ke tujuan Hormuz. Cara baca: tab Import vs export membandingkan volume dagang; tab Port calls menunjukkan jumlah kunjungan kapal.",
    "p2": "Pola aktivitas pelabuhan per bulan. Cara baca: tab pertama membandingkan musim antar tahun; tab kedua melihat tren import dan export. Catatan: 2024 hanya sampai 27 Oktober, jadi Okt-Des tidak sebanding.",
    "p3": "10 pelabuhan dengan estimasi import + export (AIS) terbesar. Cara baca: biru = terpetakan ke tujuan Hormuz; abu-abu = pelabuhan konteks.",
    "t1": "Jumlah kapal per hari terhadap rata-rata 7 hari dan kondisi normal sebelum krisis. Cara baca: garis di bawah garis kondisi normal = lebih sepi; kembali ke garis normal = pulih.",
    "t2": "Lalu lintas dan biaya atau pengalihan pada periode yang beririsan, per minggu. Cara baca: tiga grafik berbagi sumbu waktu, jadi baca ke bawah pada minggu yang sama.",
    "t3": "Sudut pandang tambahan atas lalu lintas. Cara baca: lihat keterangan di tiap tab.",
    "t4": "Rentang hari berturut-turut saat rata-rata 7 hari di bawah {thr}% dari biasanya. Cara baca: tiap baris = satu periode gangguan; makin tinggi batas (diatur di filter), makin banyak periode yang muncul.",
}


def _note_html(sub):
    t = html.escape(sub)
    for lab in ("Cara baca:", "Catatan:"):
        t = t.replace(lab, f"<b>{lab}</b>")
    return t


_PANEL_SEQ = [0]


def panel(n, title, sub="", sim=False):
    _PANEL_SEQ[0] += 1
    box = st.container(border=True, key=f"panel_{_PANEL_SEQ[0]}") if NEW_API else st.container(border=True)
    chip = '<span class="sim">Simulasi</span>' if sim else ""
    with box:
        st.markdown(
            f'<div class="ph"><span class="pn">{n}</span><span class="pt">{html.escape(title)}</span>{chip}</div>'
            f'<div class="ps">{_note_html(sub)}</div>',
            unsafe_allow_html=True,
        )
    return box


def insight_card(title, rows):
    if not rows:
        body = '<div class="ins-v">Belum ada cukup data untuk menyusun temuan pada filter ini. Coba longgarkan filter.</div>'
    else:
        body = "".join(
            f'<div class="ins-row"><div class="ins-k">{html.escape(k)}</div><div class="ins-v">{html.escape(v)}</div></div>'
            for k, v in rows)
    st.markdown(f'<div class="ins"><div class="ins-h">{html.escape(title)}</div>{body}</div>', unsafe_allow_html=True)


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
    with st.expander("Kamus indikator & sumber data"):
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


def _fshadow():
    return st.session_state.setdefault("_fshadow", {})


def fget(tag, name, default):
    """Pilihan terakhir pengguna. Tetap ada setelah pindah halaman (widget Streamlit dihapus saat tidak ditampilkan)."""
    return _fshadow().get(f"{tag}.{name}.{st.session_state.get('fr_' + tag, 0)}", default)


def fput(tag, name, val):
    _fshadow()[f"{tag}.{name}.{st.session_state.get('fr_' + tag, 0)}"] = val
    return val


def fcur(tag, name, default):
    """Nilai filter saat ini (dibaca sebelum widget-nya digambar, untuk menghitung pilihan yang tersedia)."""
    k = fk(tag, name)
    v = st.session_state[k] if k in st.session_state else fget(tag, name, default)
    if name.endswith("_date") and not (isinstance(v, (tuple, list)) and len(v) == 2):
        return default
    return v


NO_DATA = "\u2063"   # penanda tak terlihat; skrip di bawah memberi warna gelap pada baris yang bertanda ini
_ND_RULES = []


def _emit_nd_css():
    """Cadangan tanpa skrip: warnai K opsi terakhir (opsi kosong selalu di bawah) pada dropdown filter yang sedang fokus.
    Dinonaktifkan otomatis bila skrip pewarna berjalan (html[data-nd-js]), karena skrip lebih akurat saat mengetik."""
    rules = [
        f'html:not([data-nd-js]) body:has([class*="st-key-{n}__"] input:focus) [role="listbox"] [role="option"]:nth-last-child(-n+{k})'
        '{background:#d6dce6 !important;color:#4b5563 !important;border:4px solid transparent !important;background-clip:padding-box !important;box-sizing:border-box !important;border-radius:13px !important}'
        for n, k in _ND_RULES if k > 0]
    _ND_RULES.clear()
    if rules:
        with (st.container(key="ndcss") if NEW_API else st.container()):
            st.markdown("<style>" + "".join(rules) + "</style>", unsafe_allow_html=True)


try:
    import inspect
    _MS_SELECT_ALL = "select_all" in inspect.signature(st.multiselect).parameters
except Exception:
    _MS_SELECT_ALL = False


def w_multi(col, tag, name, label, options, avail=None, placeholder="Semua", default=None):
    """Pilihan ganda. Kosong = semua. Pilihan yang pasti kosong diberi tanda dan diletakkan di bawah."""
    cur = [x for x in fget(tag, name, default or []) if x in options]
    opts, kw = list(options), {}
    if avail is not None:
        opts = [o for o in options if o in avail] + [o for o in options if o not in avail]
        kw["format_func"] = lambda x: x if x in avail else f"{x}{NO_DATA}"
        _ND_RULES.append((name, len([o for o in options if o not in avail and o not in cur])))
    if NEW_API:
        kw["placeholder"] = placeholder
    if _MS_SELECT_ALL:
        kw["select_all"] = False   # sembunyikan opsi bawaan "Select all"
    v = col.multiselect(label, opts, default=cur, key=fk(tag, name), **kw)
    return fput(tag, name, list(v))


def w_select(col, tag, name, label, options, avail=None, radio=False, default=None):
    cur = fget(tag, name, default if default in options else options[0])
    idx = options.index(cur) if cur in options else 0
    kw = {}
    if avail is not None:
        kw["format_func"] = lambda x: x if x in avail else f"{x}{NO_DATA}"
    if radio:
        v = col.radio(label, options, index=idx, key=fk(tag, name), horizontal=True, **kw)
    else:
        v = col.selectbox(label, options, index=idx, key=fk(tag, name), **kw)
    return fput(tag, name, v)


def _chip_text(label, vals):
    vals = [str(v) for v in vals]
    shown = ", ".join(vals[:2]) + (f" +{len(vals) - 2}" if len(vals) > 2 else "")
    return f"{label}: {shown}"


def fdeco():
    """Aksen laut/kapal untuk kotak filter: kapal mini di kanan atas dan garis ombak di dasar."""
    return ""   # aksen kapal di kotak filter dihapus; garis ombak di dasar tetap


def filter_footer(tag, items, note=False):
    """Tombol atur ulang dan daftar filter yang sedang mempersempit data. items: (nama, teks bila aktif atau None)."""
    act = [f"{n}: {t}" if not t.startswith(n + ":") else t for n, t in items if t]

    def _reset():
        st.session_state["fr_" + tag] = st.session_state.get("fr_" + tag, 0) + 1

    box = st.container(key=f"ffoot_{tag}") if NEW_API else st.container()
    with box:
        c1, c2 = st.columns([1, 4])
        kw = {"icon": ":material/restart_alt:"} if NEW_API else {}
        c1.button("Atur ulang filter", key=f"reset_{tag}", on_click=_reset, **kw)
        if act:
            c2.markdown('<div class="fchips">' + "".join(f'<span class="fchip on">{html.escape(a)}</span>' for a in act) + "</div>",
                        unsafe_allow_html=True)
        else:
            c2.markdown('<div class="fchips"><span class="fchip">Semua data ditampilkan (belum ada filter yang digunakan)</span></div>',
                        unsafe_allow_html=True)
        st.markdown('<div class="fwave"></div>', unsafe_allow_html=True)


def biz_filters(base, comm_src, has_detail, gran_default=None):
    """Lima filter yang sama untuk halaman Biaya & Risiko dan Paparan Aset (tersimpan bersama)."""
    T = "biz"
    status_opts = sorted(base["transit_status_group"].dropna().unique().tolist())
    comm_opts = sorted(comm_src["commodity_clean"].dropna().unique().tolist())
    dest_opts = sorted(comm_src["destination_clean"].dropna().unique().tolist())
    RR = ["Dialihkan", "Tidak dialihkan"]
    full_rng = tuple(date_bounds(base["transit_date"]))
    rr_str = lambda v: v[0] if isinstance(v, (list, tuple)) and len(v) == 1 else "Semua"

    def sub(skip=None):
        """Data dengan semua filter saat ini kecuali satu (untuk menghitung pilihan tersedia dan penyebab kosong)."""
        g = lambda n, d: fcur(T, n, d)
        return filter_frame(
            base,
            None if skip == "tanggal" else g("b_date", full_rng),
            None if skip == "status" else g("b_status", []),
            "Semua" if skip == "pengalihan" else rr_str(g("b_rr", [])),
            None if (skip == "komoditas" or not has_detail) else g("b_comm", []),
            None if (skip == "tujuan" or not has_detail) else g("b_dest", []))

    av_status = set(sub("status")["transit_status_group"].unique())
    av_comm = set(sub("komoditas")["commodity_clean"].unique()) if has_detail else None
    av_dest = set(sub("tujuan")["destination_clean"].unique()) if has_detail else None
    s_rr = sub("pengalihan")
    av_rr = ({"Dialihkan"} if s_rr["is_rerouted"].any() else set()) | \
            ({"Tidak dialihkan"} if (~s_rr["is_rerouted"]).any() else set())
    with st.expander("Filter", expanded=True):
        st.markdown('<div class="fscope"><span>Filter ini hanya berlaku di halaman Biaya &amp; Risiko Transit dan Paparan Aset &amp; Tujuan. Filter <b class="nd-sw">abu-abu</b> tidak dapat menghasilkan data.</span>' + fdeco() + '</div>', unsafe_allow_html=True)
        c1, c2, c3 = st.columns([1.2, 1.3, 1.6])
        drange = pick_range(c1, "Rentang tanggal", base["transit_date"], fk(T, "b_date"), T, "b_date")
        sel_status = w_multi(c2, T, "b_status", "Status transit", status_opts, av_status, "Semua status")
        sel_rr = w_multi(c3, T, "b_rr", "Status pengalihan rute", RR, av_rr, "Semua rute")
        reroute = rr_str(sel_rr)
        d1, d2, d3 = st.columns([1.2, 1.3, 1.6])
        sel_comm = w_multi(d1, T, "b_comm", "Komoditas", comm_opts, av_comm, "Semua komoditas")
        sel_dest = w_multi(d2, T, "b_dest", "Tujuan tercatat", dest_opts, av_dest, "Semua tujuan")
        gran = None
        if gran_default:
            gran = w_select(d3, T, "b_gran", "Agregasi waktu (Hanya mengubah grafik, bukan angka).", ["Harian", "Mingguan", "Bulanan"], radio=True, default=gran_default)
        if not has_detail:
            st.caption("Filter komoditas dan tujuan baru memengaruhi panel 4. "
                       "Siapkan tabel detail risiko agar berlaku ke semua panel (lihat docstring app.py).")
        _emit_nd_css()
        filter_footer(T, [
            ("Tanggal", f"{drange[0]:%d/%m/%Y} sampai {drange[1]:%d/%m/%Y}" if drange is not None and tuple(drange) != full_rng else None),
            ("Status", _chip_text("Status", sel_status) if sel_status else None),
            ("Pengalihan", reroute if reroute != "Semua" else None),
            ("Komoditas", _chip_text("Komoditas", sel_comm) if sel_comm else None),
            ("Tujuan", _chip_text("Tujuan", sel_dest) if sel_dest else None)])
    return dict(drange=drange, status=sel_status, reroute=reroute, comm=sel_comm, dest=sel_dest, gran=gran, sub=sub)


def empty_by_filters(F, title="Belum ada data untuk kombinasi filter ini", ok=lambda x: not x.empty):
    bad = [n for n in ("tanggal", "status", "pengalihan", "komoditas", "tujuan") if ok(F["sub"](n))]
    empty_state("biz", title, [n.capitalize() for n in bad])


def empty_state(tag, title, culprits, hint=""):
    """Kartu penjelasan saat data kosong: alasan dan langkah berikutnya."""
    if culprits:
        why = ("Tidak ada data yang memenuhi semua pilihan Anda sekaligus. "
               f"Penyebab utama: <b>{html.escape(' dan '.join(culprits))}</b>.")
        step = (f"Ubah atau kosongkan filter <b>{html.escape(' / '.join(culprits))}</b>, "
                "atau tekan <b>Atur ulang filter</b> untuk kembali ke semua data.")
    else:
        why = "Data memang belum tersedia untuk pilihan ini."
        step = "Tekan <b>Atur ulang filter</b>. Bila tetap kosong, pilih <b>Muat ulang data</b> di menu samping."
    st.markdown(html_block(f"""<div class="empty"><div class="empty-i">!</div><div>
        <div class="empty-t">{html.escape(title)}</div><div class="empty-p">{why}</div>
        <div class="empty-p"><b>Langkah selanjutnya:</b> {step}</div>{f'<div class="empty-p">{hint}</div>' if hint else ''}
        </div></div>"""), unsafe_allow_html=True)



def pick_range(col, label, series, key, tag=None, name=None):
    lo, hi = date_bounds(series)
    if lo is None:
        col.caption("Tanggal tidak tersedia")
        return None
    cur = (lo, hi)
    if tag:
        c = fget(tag, name, cur)
        if isinstance(c, (tuple, list)) and len(c) == 2:
            cur = (min(max(c[0], lo), hi), min(max(c[1], lo), hi))
    v = col.date_input(label, value=cur, min_value=lo, max_value=hi, key=key)
    if isinstance(v, (tuple, list)) and len(v) == 2:
        if tag:
            fput(tag, name, tuple(v))
        return tuple(v)
    return cur


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def _filter_cached(df, drange, statuses_t, reroute, comms_t, dests_t):
    f = df
    if drange and "transit_date" in f.columns:
        f = f[(f["transit_date"].dt.date >= drange[0]) & (f["transit_date"].dt.date <= drange[1])]
    if statuses_t and "transit_status_group" in f.columns:
        f = f[f["transit_status_group"].isin(statuses_t)]
    if reroute == "Dialihkan" and "is_rerouted" in f.columns:
        f = f[f["is_rerouted"]]
    elif reroute == "Tidak dialihkan" and "is_rerouted" in f.columns:
        f = f[~f["is_rerouted"]]
    if comms_t and "commodity_clean" in f.columns:
        f = f[f["commodity_clean"].isin(comms_t)]
    if dests_t and "destination_clean" in f.columns:
        f = f[f["destination_clean"].isin(dests_t)]
    return f


def filter_frame(df, drange, statuses, reroute, comms=None, dests=None):
    return _filter_cached(
        df,
        tuple(drange) if drange else None,
        tuple(statuses) if statuses else (),
        reroute,
        tuple(comms) if comms else (),
        tuple(dests) if dests else (),
    )


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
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
    fig.update_yaxes(tickformat="~s", title_text="Total kunjungan kapal", rangemode="tozero")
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
    fig.add_trace(go.Scatter(x=t["transit_date"], y=t["ma7"], name="Rata-rata 7 hari", mode="lines",
                             line=dict(color=BLUE, width=2.5),
                             hovertemplate="Rata-rata 7 hari: %{y:,.1f}<extra></extra>"))
    base_col = "pre_crisis_baseline_median" if t["pre_crisis_baseline_median"].notna().any() else "baseline_median"
    if t[base_col].notna().any():
        fig.add_trace(go.Scatter(x=t["transit_date"], y=t[base_col], name="Median kondisi normal sebelum krisis",
                                 mode="lines", line=dict(color=MUTED, width=1.5, dash="dot"),
                                 hovertemplate="Kondisi normal: %{y:,.1f}<extra></extra>"))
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
        fig.add_trace(go.Scatter(x=w["minggu"], y=w["baseline"], mode="lines", name="Kondisi normal (sebelum krisis)",
                                 line=dict(color=MUTED, width=1.5, dash="dot"),
                                 hovertemplate="Kondisi normal: %{y:,.1f}<extra></extra>"))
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
        x=t["transit_date"], y=t["pct_of_pre_crisis_baseline"], mode="lines", name="% dari biasanya",
        line=dict(color=BLUE, width=2.5),
        hovertemplate="%{x|%d %b %Y}<br>%{y:,.1f}% dari biasanya<extra></extra>",
    ))
    fig.add_hline(y=100, line=dict(color=MUTED, width=1, dash="dot"))
    fig.add_annotation(x=0, xref="paper", y=100, yref="y", text="Kondisi normal (sebelum krisis) = 100%",
                       showarrow=False, xanchor="left", yanchor="bottom", yshift=3,
                       font=dict(size=11, color=MUTED))
    if thr is not None:
        fig.add_hline(y=thr, line=dict(color=ORANGE, width=1.5, dash="dash"))
        fig.add_annotation(x=1, xref="paper", y=thr, yref="y", text=f"Ambang peringatan {thr}%",
                           showarrow=False, xanchor="right", yanchor="top", yshift=-3,
                           font=dict(size=11, color=ORANGE))
    style(fig, height=300, legend=False)
    fig.update_yaxes(title_text="% dari biasanya", rangemode="tozero", ticksuffix="%")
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


# (halaman, judul, pertanyaan, warna bar, warna ubin KPI, warna ikon): sama dengan nada kartu KPI
HOME_CARDS = [
    (1, "Biaya & Risiko Transit", "Berapa biaya transit, penalti pengalihan rute, dan keterlambatan?", "#f47230", "#fff0e6", "#ffe9db", "#c4500f"),
    (2, "Paparan Aset & Tujuan", "Komoditas dan pelabuhan tujuan mana yang asetnya paling berisiko?", "#d92d20", "#fde8e6", "#fde3e0", "#c0281c"),
    (3, "Aktivitas Pelabuhan", "Seberapa ramai pelabuhan di masa normal, sebagai pembanding?", "#00b894", "#e4f8f2", "#def5ee", "#0b8a6c"),
    (4, "Lalu Lintas Hormuz", "Apakah jumlah kapal yang melintas turun dibanding biasanya?", "#257de0", "#e8f1fe", "#e3eefc", "#1f6fc9"),
    (5, "Tata Kelola Data", "Apakah datanya lengkap dan dapat dipercaya?", "#0e3d7e", "#eef4fc", "#e8eefa", "#0e3d7e"),
]



def _go(i):
    st.session_state["nav"] = i
    st.session_state["_scroll_top"] = True

def page_home(df_risk, df_trend, df_detail=None):
    base = df_detail if df_detail is not None and not df_detail.empty else df_risk
    kp = kpis(base)
    t = df_trend.sort_values("transit_date") if not df_trend.empty else df_trend
    pct = low_pct = low_day = None
    last_day = None
    if not t.empty:
        last = t.iloc[-1]
        pct = last.get("pct_of_pre_crisis_baseline")
        last_day = last["transit_date"]
        _, low_pct, low_day = low_periods(t, 50)

    st.markdown(html_block(f"""
        <div class="home-hero">
          <div class="hh-t">
            <div class="hh-e">Selamat datang</div>
            <div class="hh-q">Seberapa besar risiko pelayaran di Selat Hormuz, dan apa dampaknya bagi kapal kita?</div>
            <div class="hh-p">Dashboard ini merangkum biaya, aset berisiko, dan lalu lintas kapal di Selat Hormuz dalam bahasa sederhana. Mulai dari angka utama di bawah, lalu buka halaman yang Anda perlukan.</div>
            <div class="hh-c"><span>{kp['transits']:,.0f} transit dianalisis</span><span class="w">Data risiko = skenario simulasi</span>
              <span>Lalu lintas dari API publik</span></div>
          </div>
          <div class="hh-i">{_ship_svg(True, waves=False)}</div><div class="hh-w w1"></div><div class="hh-w w2"></div>
        </div>"""), unsafe_allow_html=True)

    kbox = st.container(border=True, key="panel_home_kpi") if NEW_API else st.container(border=True)
    with kbox:
        section("Angka utama", "Seluruh data, tanpa filter. Buka halaman terkait untuk menyaring dan melihat rinciannya.")
        kpi_row([
            ("Total aset berisiko", fmt_usd(kp["asset"]), "Dari nilai kapal + muatan kargo (data simulasi)", "bad"),
            ("Total biaya transit", fmt_usd(kp["cost"]), f"{fmt_usd(kp['avg_cost'])} rata-rata per transit", "gold"),
            ("Transit dialihkan", f"{kp['rerouted']:,.0f}", f"{kp['reroute_share']:.1f}% dari seluruh transit", "warm"),
            ("Aktivitas lintasan kapal", "-" if pct is None or pd.isna(pct) else f"{pct:.1f}%",
             _vs_normal(pct, last_day, True), "cool"),
        ], wrap=False)

    rows = [("Risiko", f"{kp['reroute_share']:.1f}% transit harus dialihkan rutenya, dengan aset berisiko sekitar {fmt_usd(kp['asset'])}."),
            ("Biaya", f"Total biaya transit {fmt_usd(kp['cost'])}; penalti pengalihan rute saja {fmt_usd(kp['penalty'])}.")]
    if pct is not None and not pd.isna(pct) and low_pct is not None:
        rows.append(("Lalu lintas", f"Jumlah kapal terakhir {pct:.1f}% dari hari normal. Titik tersepi {low_pct:.1f}% "
                                    f"pada {low_day:%d/%m/%Y}."))
    insight_card("Gambaran singkat", rows)

    nbox = st.container(border=True, key="panel_home_nav") if NEW_API else st.container(border=True)
    with nbox:
        section("Mau lihat apa?", "Pilih halaman sesuai pertanyaan Anda.")
        cols = st.columns(3)
        for k, (i, title, desc, *_c) in enumerate(HOME_CARDS):
            box = cols[k % 3].container(border=True, key=f"homecard_{i}") if NEW_API else cols[k % 3].container(border=True)
            with box:
                st.markdown(f'<div class="hc"><div class="hc-t">{html.escape(title)}</div><div class="hc-d">{html.escape(desc)}</div>'
                            f'<span class="hc-i"><svg viewBox="0 0 24 24" fill="none" stroke-width="1.8" stroke-linecap="round" '
                            f'stroke-linejoin="round">{NAV_ICONS[i]}</svg></span></div>', unsafe_allow_html=True)
                st.button("Buka halaman  \u2192", key=f"home_go_{i}", on_click=_go, args=(i,))

    steps = "".join(f'<div class="gs"><div class="gs-n">{n}</div><div><div class="gs-t">{html.escape(t_.split(". ", 1)[1])}</div>'
                    f'<div class="gs-d">{html.escape(d_)}</div></div></div>' for n, (t_, d_) in enumerate(GUIDE_STEPS, 1))
    st.markdown(f'<div class="ins"><div class="ins-h">Cara membaca dashboard</div><div class="gsw">{steps}</div></div>',
                unsafe_allow_html=True)



def page_risk(df_risk, df_dc, df_detail):
    has_detail = df_detail is not None
    base = df_detail if has_detail else df_risk
    if base.empty:
        st.warning("Data risiko belum tersedia. Jalankan pembaruan data (ETL), lalu tekan Muat ulang data.")
        return

    comm_src = df_detail if has_detail else df_dc
    F = biz_filters(base, comm_src, has_detail, default_granularity(base))
    drange, sel_status, reroute = F["drange"], F["status"], F["reroute"]
    sel_comm, sel_dest, gran = F["comm"], F["dest"], F["gran"]

    f = filter_frame(base, drange, sel_status, reroute,
                     sel_comm if has_detail else None, sel_dest if has_detail else None)
    f_dc = filter_dc(df_dc, sel_status, sel_comm, sel_dest, reroute)
    if f.empty:
        empty_by_filters(F)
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
         asset_delta or "Dari nilai kapal + muatan kargo (data simulasi)",
         "Seberapa besar risiko di Selat Hormuz, dan apa yang perlu ditindaklanjuti?", "",
         risk_hero_answer(kp, g_hero) if g_hero is not None else risk_hero_answer(kp, None),
         [(f"Periode {period_txt}", False), ("Data skenario simulasi", True),
          (f"{kp['rerouted']:,.0f} transit dialihkan", False)], tone="bad")
    kpi_row([
        ("Total biaya transit", fmt_usd(kp["cost"]),
         delta_pct(kp["cost"], pv.get("cost")) or f"{kp['transits']:,.0f} transit", ""),
        ("Rata-rata biaya per transit", fmt_usd(kp["avg_cost"]),
         delta_pct(kp["avg_cost"], pv.get("avg_cost")) or "Total biaya / jumlah transit", ""),
        ("Transit dialihkan", f"{kp['rerouted']:,.0f}",
         (f"{kp['reroute_share']:.1f}% dari transit | " + delta_pp(kp["reroute_share"], pv.get("reroute_share")))
         if kp_prev else f"{kp['reroute_share']:.1f}% dari transit", "warm"),
        ("Penalti pengalihan rute", fmt_usd(kp["penalty"]),
         f"{fmt_usd(kp['penalty'] / kp['rerouted']) if kp['rerouted'] else '$0'} / transit dialihkan", "bad"),
    ], pills=[("Hari keterlambatan", f"{kp['delay_days']:,.0f} hari (rata-rata {kp['avg_delay']:.2f}/transit)"),
        ("Estimasi kargo", fmt_usd(kp["cargo"])),
        ("BBM ekstra", f"{kp['fuel']:,.1f} ton"),
        *([("Biaya asuransi", fmt_usd(float(f["total_insurance_cost_usd"].sum()))),
           ("Kenaikan premi rata-rata", f"{float(f['premium_wsum'].sum()) / kp['transits']:.1f}%")]
          if has_detail and has_ext(f) and kp["transits"] else [])], pills_label="Lihat rincian keterlambatan, kargo, BBM, dan asuransi")
    avg_pen = kp["penalty"] / kp["rerouted"] if kp["rerouted"] else 0.0

    ts = period_series(f, gran, ["total_transit_cost_usd", "total_reroute_penalty_usd", "total_extra_fuel_tonnes"])
    g = route_compare(f)

    with panel(1, "Tren total biaya transit",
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
        st.warning("Data tujuan dan komoditas belum tersedia. Jalankan pembaruan data, lalu tekan Muat ulang data.")
        return
    has_detail = df_detail is not None and not df_detail.empty
    if not has_detail:
        st.warning("Tabel detail risiko belum tersedia, jadi filter bersama belum bisa dipakai. Jalankan pembaruan data (ETL), lalu tekan Muat ulang data.")
        return
    F = biz_filters(df_detail, df_detail, True)
    drange, sel_status, reroute = F["drange"], F["status"], F["reroute"]
    sel_comm, sel_dest = F["comm"], F["dest"]
    fd0 = filter_frame(df_detail, drange, sel_status, reroute, sel_comm, sel_dest)
    f = dc_from_detail(fd0) if not fd0.empty else dc_from_detail(df_detail).iloc[0:0]
    if f.empty or f["total_asset_at_risk_usd"].sum() <= 0:
        empty_by_filters(F, "Belum ada aset berisiko untuk kombinasi filter ini",
                         ok=lambda x: not x.empty and x["total_asset_at_risk_usd"].sum() > 0)
        return

    total_asset = float(f["total_asset_at_risk_usd"].sum())
    ident = is_identified(f["destination_clean"])
    asset_unid = float(f.loc[~ident, "total_asset_at_risk_usd"].sum()) / total_asset * 100
    tr_total = float(f["total_transits"].sum())
    tr_ident = float(f.loc[ident, "total_transits"].sum()) / tr_total * 100 if tr_total else 0.0
    comm = by_dim(f, "commodity_clean").sort_values("total_asset_at_risk_usd", ascending=False)

    kpi_row([
        ("Total aset berisiko", fmt_usd(total_asset), "Pada filter aktif", "bad"),
        ("Komoditas teratas", str(comm.iloc[0]["commodity_clean"]),
         f"{comm.iloc[0]['total_asset_at_risk_usd'] / total_asset * 100:.1f}% dari total aset", ""),
        ("Aset pada tujuan tidak teridentifikasi", f"{asset_unid:.1f}%", "Tujuan disamarkan/tidak dijelaskan", "warm"),
    ], pills=[("Transit dengan tujuan teridentifikasi", f"{tr_ident:.1f}%")], pills_label="Lihat rincian identifikasi tujuan")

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
        {"Indikator": "Tujuan teridentifikasi", "Rumus / aturan": "Tujuan selain kategori Tidak teridentifikasi (Privat/Global) (Hidden, Hidden/Private, Global Port, tidak jelas)",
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


def _mapped_pills(df_map):
    """Pill rincian pelabuhan terpetakan Hormuz (ditampilkan di expander rincian KPI bagian atas halaman)."""
    if df_map is None or df_map.empty:
        return []
    return [("Kunjungan kapal (terpetakan)", f"{df_map['total_portcalls'].sum():,.0f}"),
            ("Perkiraan impor (terpetakan)", fmt_compact(df_map["total_import"].sum())),
            ("Perkiraan ekspor (terpetakan)", fmt_compact(df_map["total_export"].sum())),
            ("Kapal tanker (terpetakan)", f"{df_map['tanker_portcalls'].sum():,.0f}")]


def _ports_mapped(df_map):
    if df_map.empty:
        st.info("Belum ada pelabuhan terpetakan.")
        return
    with panel(3, "Pelabuhan terpetakan", PANEL_NOTES["p1"]):
        tab_a, tab_b = st.tabs(["Impor vs ekspor", "Kunjungan kapal"])
        with tab_a:
            show(fig_import_export_ports(df_map), key="p_p1")
        with tab_b:
            d = df_map.sort_values("total_portcalls", ascending=False)
            show(fig_hbar(d["destination_clean"], d["total_portcalls"], "%{y}<br>%{x:,.0f} kunjungan kapal",
                          xtitle="Kunjungan kapal", texts=[fmt_compact(v) for v in d["total_portcalls"]],
                          height=max(220, 56 * len(d) + 90)), key="p_p2")
        table_view(df_map, "pelabuhan_terpetakan.csv")


def page_ports(df_map):
    years_avail = [2024, 2023, 2022, 2021, 2020, 2019]
    with st.expander("Filter", expanded=True):
        st.markdown('<div class="fscope"><span>Filter ini hanya berlaku di halaman Aktivitas pelabuhan.</span>' + fdeco() + '</div>', unsafe_allow_html=True)
        f1, f2, f3, f4 = st.columns([1.4, 1.3, 1.3, 1])
        sel_years = w_multi(f1, "port", "p_years", "Tahun", years_avail, None, "Semua tahun")
        df = load_monthly_ports(tuple(sel_years or years_avail))
        countries = sorted(df["country"].dropna().unique().tolist()) if not df.empty else []
        sel_c = w_multi(f2, "port", "p_country", "Negara", countries, None, "Semua negara")
        if sel_c and not df.empty:
            df = df[df["country"].isin(sel_c)]
        ports = sorted(df["portname"].dropna().unique().tolist()) if not df.empty else []
        sel_p = w_multi(f3, "port", "p_port", "Pelabuhan", ports, None, "Semua pelabuhan")
        if sel_p and not df.empty:
            df = df[df["portname"].isin(sel_p)]
        f4.markdown('<span class="chkpad"></span>', unsafe_allow_html=True)
        only_map = f4.checkbox("Hanya terpetakan Hormuz", value=bool(fget("port", "p_only", False)), key=fk("port", "p_only"))
        fput("port", "p_only", only_map)
        n_map = int(df["is_hormuz_mapped_port"].sum()) if (not df.empty and "is_hormuz_mapped_port" in df.columns) else 0
        if only_map and not df.empty:
            df = df[df["is_hormuz_mapped_port"]]
        filter_footer("port", [
            ("Tahun", _chip_text("Tahun", sel_years) if sel_years and set(sel_years) != set(years_avail) else None),
            ("Negara", _chip_text("Negara", sel_c) if sel_c else None),
            ("Pelabuhan", _chip_text("Pelabuhan", sel_p) if sel_p else None),
            ("Pilihan", "hanya pelabuhan terpetakan Hormuz" if only_map else None)])

    if df.empty:
        st.markdown("##### Aktivitas pelabuhan")
        empty_state("port", "Belum ada aktivitas pelabuhan untuk pilihan ini",
                    (["Hanya terpetakan Hormuz"] if only_map and n_map == 0 else []) or (["Pelabuhan"] if sel_p else []))
        _ports_mapped(df_map)
        return

    kpi_row([
        ("Total kunjungan kapal", f"{df['total_portcalls'].sum():,.0f}", "Seluruh jenis kapal", "cool"),
        ("Kunjungan kapal kargo", f"{df['cargo_portcalls'].sum():,.0f}", "Kapal kargo", "cool"),
        ("Perkiraan volume perdagangan", fmt_compact(df["total_trade_volume"].sum()), "Impor + ekspor (sinyal kapal)", "good"),
    ], title="Aktivitas pelabuhan",
        pills=[("Kunjungan kapal kontainer", f"{df['container_portcalls'].sum():,.0f}")] + _mapped_pills(df_map),
        pills_label="Lihat rincian kunjungan kapal")

    with panel(1, "Pola bulanan", PANEL_NOTES["p2"]):
        tab_a, tab_b = st.tabs(["Kunjungan kapal per tahun (musiman)", "Impor & ekspor bulanan"])
        with tab_a:
            show(fig_seasonal(df), key="p_p3")
        with tab_b:
            show(fig_import_export_trend(df), key="p_p5")

    with panel(2, "10 pelabuhan teratas menurut volume perdagangan",
               PANEL_NOTES["p3"]):
        legend_chips([(BLUE, "Terpetakan ke tujuan Hormuz"), (DEEMPH, "Pelabuhan konteks")])
        top = (df.groupby(["portid", "portname", "country", "is_hormuz_mapped_port"], as_index=False)
               [["total_portcalls", "total_import", "total_export", "total_trade_volume"]].sum()
               .sort_values("total_trade_volume", ascending=False).head(10))
        show(fig_hbar(top["portname"], top["total_trade_volume"], "%{y}<br>Volume: %{x:,.0f}",
                      colors=[BLUE if m else DEEMPH for m in top["is_hormuz_mapped_port"]],
                      texts=[fmt_compact(v) for v in top["total_trade_volume"]],
                      xtitle="Perkiraan volume", height=max(220, 44 * len(top) + 90)), key="p_p4")
        table_view(top, "top_pelabuhan.csv", "Lihat tabel 10 pelabuhan teratas")
    _ports_mapped(df_map)
    insight_card("Temuan & rekomendasi", ports_insights(df, df_map))
    dictionary([
        {"Indikator": "Port calls & estimasi import/export",
         "Rumus / aturan": "Agregasi bulanan dari harian; estimasi AIS, bukan statistik bea cukai",
         "Sumber": "mart.mv_port_activity_monthly"},
        {"Indikator": "Pelabuhan terpetakan Hormuz", "Rumus / aturan": "Terhubung lewat cln.cln_map_destination_port",
         "Sumber": "mart.mv_hormuz_mapped_ports_summary"},
    ])


def _vs_normal(pct, day, strong):
    """Keterangan KPI: perbandingan dengan hari normal (normal = 100%)."""
    if pct is None or pd.isna(pct):
        return "dari hari normal"
    d = f"{day:%d/%m/%Y}" if day is not None and pd.notna(day) else "-"
    diff = 100 - float(pct)
    if diff > 0:
        return f"dari hari normal (turun {diff:.1f}%, per {d})"
    return f"dari hari normal (naik {abs(diff):.1f}%, lebih ramai, per {d})"


def page_traffic(df_trend, df_risk=None):
    if df_trend.empty:
        st.warning("Data lalu lintas belum tersedia. Jalankan pembaruan data, lalu tekan Muat ulang data.")
        return
    full_rng = tuple(date_bounds(df_trend["transit_date"]))
    with st.expander("Filter", expanded=True):
        st.markdown('<div class="fscope"><span>Filter ini hanya berlaku di halaman Lalu lintas Hormuz.</span>' + fdeco() + '</div>', unsafe_allow_html=True)
        c1, c2, c3 = st.columns([1.5, 1.5, 2.5])
        drange = pick_range(c1, "Rentang tanggal lalu lintas", df_trend["transit_date"], fk("traf", "t_date"), "traf", "t_date")
        thr = c2.slider("Batas dianggap sepi (% dari biasanya)", 10, 100, int(fget("traf", "t_thr", 50)), 5, key=fk("traf", "t_thr"))
        fput("traf", "t_thr", thr)
        c3.caption("Hari dianggap sepi bila jumlah kapal (rata-rata 7 hari) di bawah persen ini dari kondisi normal sebelum krisis. "
                   "Batas hanya memengaruhi tabel periode sepi dan garis batas pada grafik.")
        filter_footer("traf", [
            ("Tanggal", f"{drange[0]:%d/%m/%Y} sampai {drange[1]:%d/%m/%Y}" if drange is not None and tuple(drange) != full_rng else None),
            ("Batas sepi", f"{thr}% dari biasanya" if thr != 50 else None)])
    t = df_trend
    if drange:
        t = t[(t["transit_date"].dt.date >= drange[0]) & (t["transit_date"].dt.date <= drange[1])]
    if t.empty:
        empty_state("traf", "Belum ada data lalu lintas pada rentang tanggal ini", ["Tanggal"],
                    f"Data lalu lintas tersedia {full_rng[0]:%d/%m/%Y} sampai {full_rng[1]:%d/%m/%Y}.")
        return
    t = t.sort_values("transit_date")
    last = t.iloc[-1]
    periods, low_pct, low_day = low_periods(t, thr)
    pct = last["pct_of_pre_crisis_baseline"]

    kpi_row([
        ("Rata-rata kapal per hari", f"{t['n_total'].mean():.1f}", "Semua tipe kapal", "cool"),
        ("Aktivitas lintasan kapal", "-" if pd.isna(pct) else f"{pct:.1f}%", _vs_normal(pct, last["transit_date"], True), "warm"),
        ("Titik tersepi (rata-rata mingguan)", "-" if low_pct is None else f"{low_pct:.1f}%",
         _vs_normal(low_pct, low_day, False), "warm"),
    ], pills=[("Tanker per hari", f"{t['n_tanker'].mean():.1f}"),
        ("Kargo per hari", f"{t['n_cargo'].mean():.1f}"),
        ("Rata-rata 7 hari terakhir", "-" if pd.isna(last["ma7"]) else f"{last['ma7']:.1f}"),
        *([("Hari di bawah ambang", f"{int((t['pct_of_pre_crisis_baseline'] < thr).sum())} dari "
                                    f"{int(t['pct_of_pre_crisis_baseline'].notna().sum())} hari")]
          if t["pct_of_pre_crisis_baseline"].notna().any() else [])], pills_label="Lihat rincian aktivitas lintasan kapal")

    with panel(1, "Kapal per hari vs rata-rata 7 hari dan kondisi normal",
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
                st.markdown(f'<div class="ps">Periode beririsan: {lo:%d/%m/%Y} sampai {hi:%d/%m/%Y}. '
                            '<b>Catatan:</b> minggu pertama dan terakhir bisa tidak penuh. Dibaca sebagai pola berdampingan, bukan sebab-akibat.</div>',
                            unsafe_allow_html=True)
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
                                             "baseline": "Kondisi normal", "transits": "Transit", "rer": "Transit dialihkan",
                                             "cost": "Total biaya (USD)", "reroute_pct": "Porsi dialihkan (%)"}),
                           "lalu_lintas_vs_biaya_mingguan.csv")

    with panel(3, "Telaah lebih lanjut", PANEL_NOTES["t3"]):
        has_types = any(c in t.columns and t[c].notna().any()
                        for c in ["n_container", "n_dry_bulk", "n_general_cargo", "n_roro"])
        tabs = st.tabs(["% terhadap kondisi normal", "Komposisi tanker vs kargo"] + (["Tipe kapal kargo"] if has_types else []))
        with tabs[0]:
            if t["pct_of_pre_crisis_baseline"].notna().any():
                st.caption("Di bawah 100% = lebih sepi dari kondisi normal. Biasanya = median kapal per hari sebelum awal krisis "
                           "(dihitung di mart dari data yang dimuat).")
                show(fig_baseline_pct(t, thr), key="t_p2")
            else:
                st.info("pre_crisis_baseline_median kosong (NULL) di mart, jadi persentasenya tidak bisa dihitung. Periksa kunci preCrisisBaselineMedian pada payload API.")
        with tabs[1]:
            st.caption("Total kapal = kapal tanker + kapal kargo.")
            show(fig_traffic_mix(t), key="t_p3")
        for tab_cargo in tabs[2:]:
          with tab_cargo:
            if has_types:
                st.caption("Rincian kapal kargo menurut jenisnya. Jangan dijumlahkan dengan kapal tanker, karena sudah termasuk dalam kapal kargo.")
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
            st.info("Rata-rata 7 hari atau kondisi normal belum tersedia. Muat ulang data setelah data API terisi.")
        elif periods.empty:
            st.success(f"Tidak ada periode di bawah {thr}% dari biasanya. Titik tersepi (rata-rata mingguan) {low_pct:.1f}% "
                       f"pada {low_day:%d/%m/%Y}.")
        else:
            table(periods)
        table_view(trend_display(t), "tren_chokepoint.csv", "Lihat tabel data")

    insight_card("Temuan & rekomendasi", traffic_insights(t))
    dictionary([
        {"Indikator": "Jumlah kapal per hari (total, tanker, kargo)", "Rumus / aturan": "Total kapal = kapal tanker + kapal kargo, dihitung per hari",
         "Sumber": "mart.mv_hormuz_daily_transit_trend"},
        {"Indikator": "Rata-rata 7 hari dan kondisi normal", "Rumus / aturan": "Rata-rata jumlah kapal 7 hari terakhir, dan median jumlah kapal harian sebelum krisis",
         "Sumber": "mart.mv_hormuz_daily_transit_trend"},
        {"Indikator": "Aktivitas lintasan kapal", "Rumus / aturan": "Jumlah kapal hari itu dibagi median jumlah kapal harian sebelum krisis, dikali 100 (di bawah 100% = lebih sepi dari normal)",
         "Sumber": "mart.mv_hormuz_daily_transit_trend"},
        {"Indikator": "Jenis kapal kargo", "Rumus / aturan": "Kontainer, curah kering, kargo umum, dan Ro-Ro (rincian dari kapal kargo)",
         "Sumber": "mart.mv_hormuz_daily_transit_trend"},
    ])


KPI_GROUPS = [
    ("Biaya & Risiko Transit", ["Total biaya transit", "Rata-rata biaya per transit", "Transit dialihkan", "Total aset berisiko"]),
    ("Paparan Aset & Tujuan", ["Komoditas teratas", "Aset pada tujuan tidak teridentifikasi"]),
    ("Aktivitas Pelabuhan", ["Kunjungan kapal (terpetakan)", "Perkiraan impor (sinyal kapal)", "Perkiraan ekspor (sinyal kapal)",
                             "Total kunjungan kapal", "Kunjungan kapal kargo", "Perkiraan volume perdagangan"]),
    ("Lalu Lintas Hormuz", ["Rata-rata kapal per hari", "Aktivitas lintasan kapal", "Titik tersepi (rata-rata mingguan)"]),
    ("Tata Kelola Data", ["Tabel data yang aktif", "Jumlah data mentah", "Data yang ditolak"]),
]

GLOSSARY = [
    ("Transit", "Satu pelayaran kapal melewati atau mencoba melewati Selat Hormuz pada data risiko."),
    ("Dialihkan (Rerouted)", "Transit yang rutenya dialihkan sehingga ada penalti, keterlambatan, dan bahan bakar tambahan."),
    ("Tertahan (Blocked/Waiting)", "Kapal yang menunggu atau berlabuh di luar selat dan belum melintas."),
    ("MA-7", "Rata-rata bergerak 7 hari dari jumlah kapal harian. Meredam hari yang kebetulan kosong atau melonjak."),
    ("Kondisi normal (sebelum krisis)", "Median jumlah kapal harian sebelum 1 Maret 2026. Dipakai sebagai pembanding kondisi normal."),
    ("Ambang peringatan", "Batas persen dari jumlah biasanya yang diatur lewat slider di halaman Lalu Lintas Hormuz. Hari atau periode di bawahnya ditandai."),
    ("Port call", "Satu kunjungan kapal ke pelabuhan."),
    ("AIS", "Sistem identifikasi otomatis kapal. Estimasi import dan export dari AIS bukan data bea cukai."),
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
    ("Data pelabuhan berakhir 27/10/2024", "Data aktivitas pelabuhan tidak beririsan dengan data Hormuz 2026. Dipakai sebagai kondisi normal, bukan kondisi krisis."),
    ("Kondisi normal (sebelum krisis) singkat", "Data API mulai 23/11/2025, sehingga kondisi normal sebelum krisis dihitung dari sekitar 3 bulan data saja."),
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
            {"Sumber": "Daily Port Activity Data and Trade Estimates (Kaggle)", "Dipakai untuk": "Gambaran aktivitas pelabuhan di masa normal",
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
        ("Tabel data yang aktif", f"{active}/{len(rec)}", "Tabel dan ringkasan data siap pakai", ""),
        ("Jumlah data mentah", "-" if not prof else f"{prof['total']:,.0f}", "Baris dari file sumber (CSV)", "cool"),
        ("Data yang ditolak", "-" if rejected is None else f"{rejected:,}", "Tidak lolos pemeriksaan kualitas", "warm"),
    ], pills=([("Kelengkapan tujuan", f"{100 - prof['tujuan_tidak_jelas'] / prof['total'] * 100:.1f}%")]
              if prof and prof["total"] > 0 else None), pills_label="Lihat rincian kelengkapan tujuan")

    with panel(1, "Kualitas data sumber", "Hasil pemeriksaan langsung pada data mentah sebelum dibersihkan."):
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
                         "Status": "Lulus (keterbatasan data sumber)" if v else "Lulus"})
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

    with panel(3, "Kesegaran dan kelengkapan data", "Rentang tanggal dan jumlah hari yang terisi pada tiap sumber."):
        stamp = load_stamp()
        table(pd.DataFrame([
            freshness_row("Transit risiko (mart risiko harian)", df_risk["transit_date"]),
            freshness_row("Lalu lintas Hormuz (API harian)", df_trend["transit_date"]),
        ]))
        st.caption(f"Terakhir diambil dari database: {stamp:%d/%m/%Y %H:%M}. Data aktivitas pelabuhan berakhir 27/10/2024 "
                   "(batas sumber). Kelengkapan = hari terisi dibagi rentang hari; data risiko tidak wajib terisi setiap hari.")

    with panel(4, "Rekonsiliasi baris antar-lapisan (stg, cln, dw, mart)", "Jumlah baris aktual pada setiap objek."):
        order = {"stg": 0, "cln": 1, "dw": 2, "mart": 3}
        view = rec.assign(_o=rec["Layer"].map(order)).sort_values(["_o", "Objek"]).drop(columns="_o")
        table(view)
        st.download_button("Unduh CSV rekonsiliasi layer", data=view.to_csv(index=False).encode("utf-8"),
                           file_name="bi_dw_001_layer_reconciliation.csv", mime="text/csv", key="dl_layer_rec")

    lim = [("Simulasi skenario:", "dataset risiko Selat Hormuz adalah simulasi multivariat, dipakai sebagai proksi analisis, bukan transaksi aktual."),
           ("Estimasi AIS:", "angka impor dan ekspor berasal dari estimasi PortWatch, bukan statistik bea cukai."),
           ("Periode tidak beririsan:", "aktivitas pelabuhan berakhir 27/10/2024, sedangkan data Hormuz mulai 2026, sehingga keduanya belum bisa dibandingkan pada tanggal yang sama dan tidak ada klaim sebab-akibat."),
           ("Tujuan tidak teridentifikasi:", "sebagian catatan bertujuan Hidden atau Global Port. Keduanya digabung karena sama-sama tidak diketahui tujuannya, sehingga tidak dapat dipetakan ke pelabuhan.")]
    items = "".join(f"<li><b>{html.escape(a)}</b> {html.escape(b)}</li>" for a, b in lim)
    st.markdown(f'<div class="ins"><div class="ins-h">Batasan Implementasi</div><ul class="lim">{items}</ul></div>', unsafe_allow_html=True)
    dictionary([
        {"Indikator": "Rekonsiliasi lapisan", "Rumus / aturan": "COUNT(*) aktual pada objek di schema stg, cln, dw, mart",
         "Sumber": "PostgreSQL (hormuz_dwh)"},
        {"Indikator": "Validasi nilai", "Rumus / aturan": "SUM kolom staging (cast numeric) dibandingkan SUM kolom mart",
         "Sumber": "stg.stg_transit_risk_raw vs mart.mv_hormuz_daily_risk_summary"},
    ])


# ---- Aplikasi ----


PAGE_META = [
    {"eyebrow": "Ringkasan", "title": "Beranda",
     "desc": "Gambaran singkat risiko dan lalu lintas kapal di Selat Hormuz, dan petunjuk ke halaman yang Anda perlukan.",
     "note": "Data risiko adalah skenario simulasi. Data lalu lintas berasal dari API publik."},
    {"eyebrow": "Risiko & biaya", "title": "Biaya & Risiko Transit",
     "desc": "Pantau biaya transit, penalti pengalihan rute, keterlambatan, dan aset berisiko di Selat Hormuz.",
     "note": "Data risiko adalah skenario simulasi, bukan transaksi aktual."},
    {"eyebrow": "Eksposur aset", "title": "Paparan Aset & Tujuan",
     "desc": "Peringkat aset berisiko menurut komoditas dan pelabuhan tujuan. Tujuan tersembunyi dipisahkan, tidak diperingkat.",
     "note": "Data risiko adalah skenario simulasi. Tujuan Hidden dan Global Port tidak dapat dipetakan ke pelabuhan."},
    {"eyebrow": "Data historis pelabuhan", "title": "Aktivitas Pelabuhan",
     "desc": "Aktivitas pelabuhan di masa lalu (PortWatch) sebagai gambaran kondisi normal, bukan kondisi saat krisis.",
     "note": "Impor dan ekspor adalah estimasi sinyal kapal (AIS), bukan data bea cukai. Periode data berbeda dengan data Hormuz 2026."},
    {"eyebrow": "Lalu lintas chokepoint", "title": "Lalu Lintas Selat Hormuz",
     "desc": "Jumlah kapal melintas per hari dibandingkan kondisi normal sebelum krisis, untuk menemukan hari yang tidak biasa.",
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
            <div class="eyebrow">PT Bahari Nusantara &middot; {html.escape(m['eyebrow'])}</div>
            <div class="ttl">{html.escape(m['title'])}</div>
            <div class="desc">{html.escape(m['desc'])}</div>
          </div>
          <div class="badge">{html.escape(badge_label)}<b>{html.escape(badge_value)}</b></div>
        </div>
        """),
        unsafe_allow_html=True,
    )



GUIDE_STEPS = [
    ("1. Pilih halaman", "Pakai menu di sisi kiri, atau tombol pada kartu halaman di Beranda ini."),
    ("2. Baca ringkasannya dulu", "Setiap halaman dibuka dengan kartu besar berisi jawaban singkat, diikuti empat angka utama."),
    ("3. Persempit dengan Filter", "Kotak Filter ada di atas halaman. Dibiarkan kosong berarti semua data. Tombol Atur ulang filter mengembalikan semuanya."),
    ("4. Baca grafik dan tabelnya", "Tiap grafik punya keterangan Cara baca di bawah judulnya. Lihat tabel data untuk angka rinci dan unduh CSV."),
    ("5. Lihat Temuan & rekomendasi", "Kartu di bagian bawah halaman merangkum hal yang perlu diperhatikan dalam kalimat singkat."),
    ("6. Perlu bantuan atau data terbaru?", "Halaman Bantuan menjelaskan istilah. Tombol Muat ulang data di menu kiri membaca ulang database."),
]

if hasattr(st, "dialog"):
    @st.dialog("Mulai dari sini", width="large")
    def guide_dialog():
        st.caption("Panduan singkat ini hanya muncul saat dashboard pertama kali dibuka. Buka lagi kapan saja lewat tombol "
                   "Panduan mulai di menu samping.")
        for t, d in GUIDE_STEPS:
            st.markdown(f"**{t}**  \n{d}")
        if st.button("Mengerti, tutup panduan", key="guide_close"):
            st.rerun()
else:
    def guide_dialog():
        with open_box("Mulai dari sini", "tbox"):
            for t, d in GUIDE_STEPS:
                st.markdown(f"**{t}**  \n{d}")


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
            st.session_state["_scroll_top"] = True
            st.rerun()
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
        _PREFETCH_AT[0] = 0.0
        st.cache_data.clear()
        st.rerun()
    st.sidebar.markdown('<div class="sb-upd">Muat ulang data hanya membaca ulang database. Tidak memproses ulang data.</div>', unsafe_allow_html=True)
    with st.sidebar:
        import streamlit.components.v1 as components
        # Skrip disuntikkan ke dokumen induk (bukan dijalankan di iframe) supaya tetap hidup walau iframe dimuat ulang.
        components.html(
            """
            <script>
            (function() {
                const win = window.parent || window;
                const D = win.document;
                const old = D.getElementById('fit-collapse-js');
                if (old) { old.remove(); }
                if (win.__fitCollapseTimer) { win.clearInterval(win.__fitCollapseTimer); }
                const sc = D.createElement('script');
                sc.id = 'fit-collapse-js';
                sc.textContent = '(' + function() {
                    function fit() {
                        const brand = document.querySelector('[data-testid="stSidebar"] .brand');
                        const wrap = document.querySelector('[data-testid="stSidebarCollapseButton"]')
                                  || document.querySelector('[data-testid="stSidebarHeader"] > button[kind="headerNoPadding"]');
                        if (!brand || !wrap) { return; }
                        const icon = wrap.querySelector('svg') || wrap.querySelector('button') || wrap;
                        const cs = getComputedStyle(brand);
                        const bb = brand.getBoundingClientRect();
                        const contentH = parseFloat(cs.height) || 64;
                        const target = bb.top + (parseFloat(cs.paddingTop) || 0) + contentH / 2;
                        const ir = icon.getBoundingClientRect();
                        const delta = target - (ir.top + ir.height / 2);
                        if (Math.abs(delta) > 0.5) {
                            const cur = parseFloat(getComputedStyle(wrap).top) || 0;
                            wrap.style.setProperty('top', (cur + delta) + 'px', 'important');
                        }
                    }
                    window.__fitCollapseTimer = setInterval(fit, 2000);
                    window.addEventListener('resize', fit);
                    setTimeout(fit, 100);
                    fit();
                } + ')();';
                D.head.appendChild(sc);
            })();
            </script>
            """,
            height=0,
        )
    return PAGES[cur]


def video_background():
    """Latar area konten: foto static/bg.jpg (atau .png/.webp) diutamakan; bila tidak ada, video bg.mp4/bg.webm."""
    for img in ("bg.jpg", "bg.jpeg", "bg.png", "bg.webp"):
        if os.path.exists(os.path.join(_BASE_DIR, "static", img)):
            st.markdown(
                html_block(f"""<style>
                html, body {{ background: linear-gradient(155deg, #e9f1fc 0%, #f5f8fc 38%, #fdf4ec 100%); }}
                .stApp, [data-testid="stMain"], [data-testid="stMainBlockContainer"] {{ background: transparent !important; }}
                [data-testid="stAppViewContainer"] {{ position: relative; z-index: 1; }}
                .bgimg {{ position: fixed; inset: 0; z-index: -1; pointer-events: none;
                    background: url("app/static/{img}") center / cover no-repeat; }}
                .bgimg::after {{ content: ""; position: absolute; inset: 0; background: linear-gradient(155deg,
                    rgba(233,241,252,.74) 0%, rgba(245,248,252,.70) 40%, rgba(253,244,236,.74) 100%); }}
                </style><div class="bgimg"></div>"""),
                unsafe_allow_html=True)
            return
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
            rgba(233,241,252,.73) 0%, rgba(245,248,252,.69) 40%, rgba(253,244,236,.73) 100%); }}
        </style>
        <div class="bgvid"><video autoplay muted loop playsinline preload="auto" src="app/static/{name}" type="{mime}"></video></div>"""),
        unsafe_allow_html=True,
    )


_ND_JS = """
(function () {
    var M = '\\u2063', BG = '#d6dce6', FG = '#4b5563';
    var w = window, d = document;
    d.documentElement.setAttribute('data-nd-js', '1');
    if (w.__nodataObs) { try { w.__nodataObs.disconnect(); } catch (e) {} }
    function rowOf(n) {
        var e = n.parentElement;
        return e ? e.closest('[role="option"], li, label') : null;
    }
    function mark() {
        d.querySelectorAll('.opt-nodata').forEach(function (e) {
            e.classList.remove('opt-nodata');
            ['background-color', 'color', 'border', 'background-clip', 'box-sizing', 'border-radius'].forEach(function (p) { e.style.removeProperty(p); });
        });
        var tw = d.createTreeWalker(d.body, NodeFilter.SHOW_TEXT, { acceptNode: function (n) {
            return n.nodeValue.indexOf(M) > -1 ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT; } });
        var n;
        while ((n = tw.nextNode())) {
            var el = rowOf(n);
            if (!el) { continue; }
            el.classList.add('opt-nodata');
            el.style.setProperty('background-color', BG, 'important');
            el.style.setProperty('color', FG, 'important');
            if (el.getAttribute('role') === 'option' || el.tagName === 'LI') {
                el.style.setProperty('border', '4px solid transparent', 'important');
                el.style.setProperty('background-clip', 'padding-box', 'important');
                el.style.setProperty('box-sizing', 'border-box', 'important');
                el.style.setProperty('border-radius', '13px', 'important');
            }
        }
    }
    var t = null;
    w.__nodataObs = new MutationObserver(function (muts) {
        if (t || !d.querySelector('[role="listbox"]')) { return; }
        t = setTimeout(function () { t = null; mark(); }, 60);
    });
    w.__nodataObs.observe(d.body, { childList: true, subtree: true });
    mark();
})();
"""


def _mark_nodata_options():
    """Beri kelas 'opt-nodata' pada opsi filter bertanda NO_DATA agar barisnya tampil gelap (Streamlit tidak punya gaya per opsi).
    Jalur 1: st.html dengan JavaScript (jalan di dokumen utama). Jalur 2: iframe components.html yang menyuntik skrip ke dokumen induk."""
    box = st.container(key="ndjs") if NEW_API else st.container()
    with box:
        try:
            st.html("<script>" + _ND_JS + "</script>", unsafe_allow_javascript=True)
            return
        except TypeError:
            pass
        import streamlit.components.v1 as components
        components.html(
            "<script>(function(){var win=window.parent||window;var D=win.document;"
            "var old=D.getElementById('nodata-js');if(old){old.remove();}"
            "var sc=D.createElement('script');sc.id='nodata-js';"
            "sc.textContent=" + __import__("json").dumps(_ND_JS) + ";D.head.appendChild(sc);})();</script>",
            height=0,
        )


def main():
    _PANEL_SEQ[0] = 0
    st.sidebar.markdown(CSS, unsafe_allow_html=True)
    if st.session_state.get("_first_load_done"):
        st.sidebar.markdown(
            "<style>.stApp[data-test-script-state='running']::before, "
            ".stApp[data-test-script-state='running']::after { display: none !important; }</style>",
            unsafe_allow_html=True,
        )
    else:
        st.session_state["_first_load_done"] = True
    st.sidebar.markdown("<style>" + "".join(f".st-key-homecard_{i} {{ --hc: {c}; --ht: {t}; --hi: {ic}; --hs: {sk}; }} .st-key-homecard_{i} button {{ background: {c} !important; }}" for i, _, _, c, t, ic, sk in HOME_CARDS) + "</style>",
                unsafe_allow_html=True)
    video_background()
    _mark_nodata_options()
    if "_booted" not in st.session_state:
        prefetch_cold()
        st.session_state["_booted"] = True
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
    with _PREFETCH_LOCK:
        _PREFETCH.clear()   # buang sisa unduhan yang tidak terpakai (mis. cache sudah hangat)

    def fmt_date(v):
        return v.strftime("%d/%m/%Y") if pd.notna(v) else "-"

    badges = [
        ("Data diperbarui", f"{load_stamp():%d/%m/%Y}"),
        ("Data transit s.d.", fmt_date(df_risk["transit_date"].max())),
        ("Data transit s.d.", fmt_date(df_risk["transit_date"].max())),
        ("Data pelabuhan s.d.", "27/10/2024"),
        ("Snapshot API s.d.", fmt_date(df_trend["transit_date"].max())),
        ("Sumber data", "PostgreSQL"),
        ("Dokumen", "BI-DW-001"),
    ]
    PAGE_NOTE[0] = PAGE_META[idx]['note']
    header(idx, *badges[idx])

    try:
        if idx == 0:
            page_home(df_risk, df_trend, df_detail)
        elif idx == 1:
            page_risk(df_risk, df_dc, df_detail)
        elif idx == 2:
            page_exposure(df_dc, df_detail)
        elif idx == 3:
            page_ports(df_map)
        elif idx == 4:
            page_traffic(df_trend, df_risk)
        elif idx == 5:
            page_governance(df_risk, df_trend, df_detail)
        else:
            page_help(df_risk, df_trend)
    except Exception as e:
        log.exception("Gagal menampilkan halaman %s", page.strip())
        st.error("Halaman ini belum dapat ditampilkan. Coba ubah filter atau muat ulang data.")
        if DEBUG:
            st.exception(e)

    if st.session_state.pop("_scroll_top", False):
        import streamlit.components.v1 as components

        components.html(
            """
            <script>
            (function() {
                const win = window.parent || window;
                win.scrollTo({ top: 0, left: 0, behavior: "instant" });
                const targets = win.document.querySelectorAll(
                    '[data-testid="stMain"], [data-testid="stMainBlockContainer"], section.main'
                );
                targets.forEach(el => { el.scrollTop = 0; });
            })();
            </script>
            """,
            height=0,
        )

main()