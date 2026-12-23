"""TechWise UI layer: theme CSS and HTML building blocks for Streamlit.

Everything visual lives here so app.py stays about logic.
Change ACCENT to re-color the whole app (also update primaryColor in
.streamlit/config.toml so native widgets match).
"""

ACCENT = "#B8F25A"  # lime. Alternatives: violet #A78BFA, cyan #67E8F9, orange #FDBA74


def _rgb(hex_color: str) -> str:
    h = hex_color.lstrip("#")
    return ",".join(str(int(h[i:i + 2], 16)) for i in (0, 2, 4))


RGB = _rgb(ACCENT)

LOGO_SVG = f"""<svg width="16" height="16" viewBox="0 0 7 7" shape-rendering="crispEdges" aria-hidden="true">
<rect x="1" y="1" width="1" height="1" fill="{ACCENT}"/><rect x="3" y="1" width="1" height="1" fill="{ACCENT}"/>
<rect x="5" y="1" width="1" height="1" fill="{ACCENT}"/><rect x="2" y="3" width="3" height="1" fill="#EDEDEF"/>
<rect x="1" y="5" width="1" height="1" fill="{ACCENT}"/><rect x="3" y="5" width="1" height="1" fill="{ACCENT}"/>
<rect x="5" y="5" width="1" height="1" fill="{ACCENT}"/></svg>"""

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600;700&family=Geist+Mono:wght@400;500&family=Doto:wght@900&display=swap');

:root {{
  --tw-accent: {ACCENT};
  --tw-glow: rgba({RGB},0.32);
  --tw-glow-soft: rgba({RGB},0.45);
  --tw-bg: #09090B;
  --tw-panel: #0F0F12;
  --tw-surface: #141417;
  --tw-surface-2: #18181C;
  --tw-line: rgba(255,255,255,.08);
  --tw-text: #EDEDEF;
  --tw-muted: #A1A1AA;
  --tw-faint: #8B8B94;
}}

/* ---------- base ---------- */
.stApp {{ background: var(--tw-bg); font-family: 'Geist', system-ui, sans-serif; }}
.stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea, .stApp button,
.stApp h1, .stApp h2, .stApp h3, .stApp td, .stApp th {{ font-family: 'Geist', system-ui, sans-serif; }}
.stApp h1, .stApp h2, .stApp h3 {{ letter-spacing: -0.035em; }}
code, .tw-mono {{ font-family: 'Geist Mono', monospace !important; }}

/* soft-fading square-dot grid behind the page */
.stApp::before {{
  content: ""; position: fixed; inset: 0; pointer-events: none; z-index: 0;
  background-image: radial-gradient(rgba(255,255,255,.11) 1.2px, transparent 1.4px);
  background-size: 22px 22px;
  -webkit-mask-image: radial-gradient(ellipse 70% 55% at 50% 0%, #000 15%, transparent 80%);
          mask-image: radial-gradient(ellipse 70% 55% at 50% 0%, #000 15%, transparent 80%);
}}

/* hide Streamlit chrome & pass clicks through transparent top header */
#MainMenu, footer, [data-testid="stDecoration"] {{ display: none !important; }}
[data-testid="stHeader"],
[data-testid="stHeader"] > div,
[data-testid="stToolbar"] {{
  background: transparent !important;
  pointer-events: none !important;
}}
[data-testid="stHeader"] button,
[data-testid="stHeader"] a {{
  pointer-events: auto !important;
}}
.block-container {{ padding-top: 3.5rem; max-width: 1200px; }}
.stElementContainer:has([data-testid="stIFrame"]),
[data-testid="stIFrame"],
iframe[height="1"],
[data-testid="stElementContainer"]:has(> [data-testid="stMarkdown"] style) {{ display: none !important; }}

/* ---------- sidebar ---------- */
[data-testid="stSidebar"] {{ background: var(--tw-panel); border-right: 1px solid rgba(255,255,255,.06); }}
[data-testid="stSidebar"] .stButton > button {{
  justify-content: flex-start; background: transparent; border: 1px solid transparent;
  color: #C9C9CF; border-radius: 10px; min-height: 40px; font-weight: 400;
}}
[data-testid="stSidebar"] .stButton > button:hover {{ background: var(--tw-surface-2); color: var(--tw-text); border-color: transparent; }}
[data-testid="stSidebar"] .stButton > button[kind="primary"] {{
  background: var(--tw-surface-2); border: 1px solid rgba(255,255,255,.1); color: var(--tw-text); font-weight: 500;
}}
.tw-side-label {{ font-size: 12px; color: var(--tw-faint); margin: 18px 0 4px 4px; }}

/* ---------- buttons ---------- */
.stButton > button, .stFormSubmitButton > button {{
  border-radius: 12px; border: 1px solid rgba(255,255,255,.1); background: var(--tw-surface);
  color: var(--tw-text); transition: border-color .2s, background .2s;
}}
.stButton > button:hover {{ border-color: rgba(255,255,255,.22); background: #1E1E23; color: #fff; }}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {{
  background: var(--tw-accent); color: #09090B; border: 0; font-weight: 600; box-shadow: 0 0 22px var(--tw-glow);
}}
.stButton > button[kind="primary"]:hover {{ background: var(--tw-accent); color: #09090B; filter: brightness(1.06); }}

/* ---------- inputs ---------- */
[data-testid="stTextInput"] input, [data-testid="stChatInput"] textarea {{ font-size: 15px; }}
[data-testid="stTextInput"] > div > div, [data-testid="stChatInput"] > div {{
  background: var(--tw-surface) !important; border: 1px solid rgba(255,255,255,.12) !important; border-radius: 16px !important;
}}
[data-testid="stChatInput"] button {{ background: var(--tw-accent) !important; border-radius: 10px !important; }}
[data-testid="stChatInput"] button svg {{ fill: #09090B !important; color: #09090B !important; }}
[data-testid="stBottom"] > div {{ background: var(--tw-bg); }}

/* ---------- chat messages ---------- */
[data-testid="stChatMessage"] {{ background: transparent; padding: 8px 0; gap: 0 !important; padding-left: 0 !important; align-items: flex-start; }}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {{
  flex-direction: row !important;
  justify-content: flex-end !important;
  width: 100% !important;
  gap: 0 !important;
}}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"] {{
  background: linear-gradient(180deg, #232329, #1B1B20);
  border: 1px solid rgba(255, 255, 255, .12);
  border-radius: 18px 18px 4px 18px;
  padding: 12px 18px !important;
  width: fit-content !important;
  max-width: 75% !important;
  margin-left: auto !important;
  margin-right: 0 !important;
  flex: 0 1 auto !important;
  overflow: visible !important;
}}
[data-testid*="stChatMessageAvatar"] {{
  display: none !important;
}}
[data-testid="stChatMessageContent"] p {{ font-size: 15px; line-height: 1.6; color: #D4D4D8; }}
[data-testid="stChatMessage"]:not(:has([data-testid="stChatMessageAvatarUser"])) [data-testid="stChatMessageContent"] {{
  min-width: 0 !important;
  max-width: 100% !important;
  overflow: visible !important;
}}
[data-testid="stChatMessage"]:not(:has([data-testid="stChatMessageAvatarUser"])) [data-testid="stMarkdownContainer"]:has(table) {{
  max-width: 100% !important;
  overflow-x: auto !important;
  overflow-y: hidden !important;
}}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"] * {{
  margin-top: 0 !important;
  margin-bottom: 0 !important;
  padding-top: 0 !important;
  padding-bottom: 0 !important;
}}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"] p {{
  color: var(--tw-text) !important;
  line-height: 1.5 !important;
}}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"] p + p {{
  margin-top: 8px !important;
}}

/* markdown tables from the model */
[data-testid="stChatMessageContent"] table {{
  width: 100%; border-collapse: separate; border-spacing: 0; font-size: 13px;
  background: var(--tw-surface); border: 1px solid var(--tw-line); border-radius: 16px; overflow: hidden;
}}
[data-testid="stChatMessageContent"] th {{ color: var(--tw-faint); font-weight: 500; font-size: 12px; text-align: left; padding: 12px 14px; border: 0; }}
[data-testid="stChatMessageContent"] td {{ padding: 10px 14px; border: 0; border-top: 1px solid rgba(255,255,255,.06); color: #C9C9CF; }}

/* ---------- reusable HTML pieces ---------- */
.tw-surf {{
  background: var(--tw-surface); border: 1px solid var(--tw-line); border-radius: 18px;
  background-image: linear-gradient(180deg, rgba(255,255,255,.045), rgba(255,255,255,0) 45%);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.06);
}}
.tw-logo {{ display:flex; align-items:center; gap:10px; font-weight:600; font-size:18px; letter-spacing:-0.02em; color: var(--tw-text); }}
.tw-logo-mark {{ width:30px; height:30px; border-radius:9px; background:var(--tw-surface-2); border:1px solid rgba(255,255,255,.1);
  display:flex; align-items:center; justify-content:center; box-shadow:0 0 18px var(--tw-glow); }}
.tw-eyebrow {{ font-family:'Geist Mono',monospace; font-size:12px; letter-spacing:.1em; color:var(--tw-accent); }}
.tw-pill {{ display:inline-flex; align-items:center; gap:8px; font-size:13px; color:#C9C9CF; background:var(--tw-surface);
  border:1px solid rgba(255,255,255,.1); padding:5px 12px 5px 5px; border-radius:999px; }}
.tw-pill b {{ font-family:'Geist Mono',monospace; font-weight:500; font-size:11px; color:#09090B; background:var(--tw-accent); padding:3px 8px; border-radius:999px; }}
.tw-hero {{ text-align:center; display:flex; flex-direction:column; align-items:center; gap:22px; padding: 40px 0 8px; position: relative; }}
.tw-hero::before {{ content:""; position:absolute; left:50%; top:-200px; width:900px; height:480px; margin-left:-450px;
  background: radial-gradient(closest-side, var(--tw-glow), transparent); z-index:-1; pointer-events:none; }}
.tw-hero h1 {{ font-size: 80px !important; line-height: 1 !important; font-weight: 600 !important; letter-spacing: -0.05em !important; margin: 0 !important; padding: 0 !important; }}
.tw-dots {{ font-family:'Doto','Geist Mono',monospace !important; font-weight:900; letter-spacing:-0.02em; color:var(--tw-accent); text-shadow:0 0 36px var(--tw-glow); }}
.tw-sub {{ font-size:19px; line-height:1.6; color:var(--tw-muted); max-width:600px; margin:0; }}
.tw-row {{ display:flex; align-items:center; gap:12px; padding:8px 0; border-bottom:1px solid rgba(255,255,255,.06); font-size:13px; }}
.tw-row:last-child {{ border-bottom:0; }}
.tw-k {{ width:44px; font-family:'Geist Mono',monospace; font-size:11px; color:var(--tw-faint); }}
.tw-num {{ font-variant-numeric: tabular-nums; }}
.tw-card {{ padding: 24px; display:flex; flex-direction:column; gap:10px; height:100%; box-sizing:border-box; }}
.tw-card h3 {{ font-size:19px !important; font-weight:600 !important; margin:0 !important; padding:0 !important; }}
.tw-card p {{ font-size:14px; line-height:1.6; color:var(--tw-muted); margin:0; }}
.tw-tag {{ font-family:'Geist Mono',monospace; font-size:12px; color:var(--tw-faint); }}
.tw-check {{ display:flex; gap:8px; align-items:center; font-size:13px; color:#C9C9CF; padding:3px 0; }}
.tw-stat {{ padding:12px 14px; display:flex; flex-direction:column; gap:4px; }}
.tw-stat span:first-child {{ font-size:12px; color:var(--tw-faint); }}
.tw-stat span:last-child {{ font-size:18px; font-weight:600; letter-spacing:-0.02em; font-variant-numeric: tabular-nums; }}
.tw-bar {{ display:flex; gap:3px; height:14px; margin:10px 0; }}
.tw-bar span {{ border-radius:4px; }}
.tw-legend {{ display:flex; flex-wrap:wrap; gap:6px 16px; font-size:12px; color:var(--tw-muted); }}
.tw-legend i {{ display:inline-block; width:8px; height:8px; border-radius:2px; margin-right:6px; }}
.tw-decoder {{ padding:14px; border-color: var(--tw-glow-soft); box-shadow: 0 0 24px var(--tw-glow); }}
.tw-decoder .head {{ display:flex; justify-content:space-between; font-size:12px; margin-bottom:6px; }}
.tw-decoder .head b {{ font-family:'Geist Mono',monospace; font-weight:500; color:var(--tw-accent); }}
.tw-decoder p {{ font-size:13px; line-height:1.55; color:#C9C9CF; margin:0; }}
.tw-note {{ padding:14px; font-size:12px; line-height:1.6; color:var(--tw-muted); }}
.tw-note b {{ color: var(--tw-text); font-size:13px; }}

.st-key-tw_cta {{
  margin-top: 40px; padding: 64px 32px 56px; border-radius: 28px; gap: 20px;
  background: var(--tw-surface); border: 1px solid rgba(255,255,255,.1);
  background-image: radial-gradient(ellipse 50% 60% at 50% 0%, rgba({RGB},0.14), transparent 70%),
                    linear-gradient(180deg, rgba(255,255,255,.045), rgba(255,255,255,0) 45%);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.06);
}}
.tw-fine {{ font-size:12px; color:var(--tw-faint); text-align:center; }}
.tw-empty {{ text-align:center; display:flex; flex-direction:column; align-items:center; gap:12px; padding:24px 0 8px; }}
.tw-empty .tw-logo-mark {{ width:60px; height:60px; border-radius:18px; box-shadow:0 0 50px var(--tw-glow); }}
.tw-empty h2 {{ font-size:30px !important; font-weight:600 !important; line-height:1.2 !important; margin:0 !important; padding:0 !important; }}
.tw-budget {{ font-size:28px; font-weight:600; letter-spacing:-0.03em; color:var(--tw-accent); font-variant-numeric: tabular-nums; text-shadow:0 0 24px var(--tw-glow); }}

/* pills / segmented control & 60fps slider */
[data-testid="stButtonGroup"] button {{ border-radius: 999px !important; }}
[data-testid="stButtonGroup"] button[aria-checked="true"], [data-testid="stButtonGroup"] button[kind$="Active"] {{
  background: rgba({RGB},0.12) !important; border-color: rgba({RGB},0.6) !important; color: var(--tw-accent) !important;
}}
[data-testid="stSlider"] {{ padding-top: 8px; }}
[data-testid="stSlider"] [role="slider"] {{ box-shadow: 0 0 14px var(--tw-glow); }}
[data-testid="stSliderThumbValue"] {{
  font-size: 18px !important;
  font-weight: 700 !important;
  color: var(--tw-accent) !important;
  text-shadow: 0 0 18px var(--tw-glow) !important;
  font-variant-numeric: tabular-nums !important;
}}

/* ---------- auth modal & ChatGPT-style pills ---------- */
[role="dialog"] {{
  background: #18181C !important;
  border: 1px solid rgba(255, 255, 255, .12) !important;
  border-radius: 24px !important;
}}
[role="dialog"] .stButton > button,
[role="dialog"] .stFormSubmitButton > button {{
  border-radius: 999px !important;
  min-height: 44px !important;
  font-size: 14px !important;
  font-weight: 500 !important;
  background: #232329 !important;
  border: 1px solid rgba(255, 255, 255, .14) !important;
  color: var(--tw-text) !important;
}}
[role="dialog"] .stButton > button:hover {{
  background: #2C2C34 !important;
  border-color: rgba(255, 255, 255, .28) !important;
}}
[role="dialog"] [data-testid="stBaseButton-primaryFormSubmit"],
[role="dialog"] .stFormSubmitButton > button[kind="primary"],
[role="dialog"] .stFormSubmitButton > button[kind="primaryFormSubmit"] {{
  background: #EDEDEF !important;
  color: #09090B !important;
  border: 0 !important;
  font-weight: 600 !important;
  box-shadow: none !important;
}}
[role="dialog"] [data-testid="stTextInput"] > div > div {{
  border-radius: 999px !important;
  padding-left: 8px !important;
}}
.st-key-dlg_google button, .st-key-dlg_ms button {{
  display: flex !important;
  align-items: center !important;
  justify-content: center !important;
  gap: 10px !important;
}}
.st-key-dlg_google button::before, .st-key-dlg_ms button::before {{
  content: "";
  display: inline-block;
  width: 18px;
  height: 18px;
  flex-shrink: 0;
  background-size: contain;
  background-repeat: no-repeat;
  background-position: center;
}}
.st-key-dlg_google button::before {{
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath fill='%234285F4' d='M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17z'/%3E%3Cpath fill='%2334A853' d='M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24z'/%3E%3Cpath fill='%23FBBC05' d='M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14z'/%3E%3Cpath fill='%23EA4335' d='M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96z'/%3E%3C/svg%3E");
}}
.st-key-dlg_ms button::before {{
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 21 21'%3E%3Crect x='1' y='1' width='9' height='9' fill='%23F25022'/%3E%3Crect x='11' y='1' width='9' height='9' fill='%237FBA00'/%3E%3Crect x='1' y='11' width='9' height='9' fill='%2300A4EF'/%3E%3Crect x='11' y='11' width='9' height='9' fill='%23FFB900'/%3E%3C/svg%3E");
}}

/* ---------- logged-in account pill & profile card ---------- */
[class*="st-key-"][class*="_acct"] [data-testid="stVerticalBlock"] {{
  gap: 0 !important;
}}
[class*="st-key-"][class*="_acct"] button {{
  border-radius: 999px !important;
  min-height: 40px !important;
  padding: 0 14px !important;
}}
.tw-prof-card {{
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 6px 2px 12px;
  border-bottom: 1px solid rgba(255, 255, 255, .08);
  margin-bottom: 10px;
}}
.tw-prof-av {{
  width: 42px;
  height: 42px;
  border-radius: 50%;
  object-fit: cover;
  border: 1px solid rgba(184, 242, 90, .45);
  flex-shrink: 0;
}}
.tw-prof-init {{
  width: 42px;
  height: 42px;
  border-radius: 50%;
  background: rgba(184, 242, 90, .14);
  border: 1px solid rgba(184, 242, 90, .4);
  color: var(--tw-accent);
  font-weight: 700;
  font-size: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}}

/* ---------- laptop comparison cards ---------- */
.tw-lap-card {{
  background: var(--tw-surface);
  border: 1px solid var(--tw-line);
  border-radius: 18px;
  padding: 20px 22px;
  margin-bottom: 14px;
  transition: border-color .2s;
}}
.tw-lap-card:hover {{
  border-color: rgba(255, 255, 255, .22);
}}
.tw-lap-head {{
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 12px;
}}
.tw-lap-title {{
  font-size: 17px;
  font-weight: 600;
  color: #EDEDEF;
}}
.tw-lap-price {{
  font-size: 20px;
  font-weight: 700;
  color: var(--tw-accent);
  font-variant-numeric: tabular-nums;
  text-shadow: 0 0 16px var(--tw-glow);
}}
.tw-badge-ram {{
  font-family: 'Geist Mono', monospace;
  font-size: 11px;
  font-weight: 500;
  padding: 3px 8px;
  border-radius: 6px;
  background: rgba(184, 242, 90, 0.12);
  color: var(--tw-accent);
  border: 1px solid rgba(184, 242, 90, 0.35);
}}
.tw-badge-soldered {{
  font-family: 'Geist Mono', monospace;
  font-size: 11px;
  font-weight: 500;
  padding: 3px 8px;
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.06);
  color: #A1A1AA;
  border: 1px solid rgba(255, 255, 255, 0.12);
}}
.tw-lap-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 8px 16px;
  font-size: 13px;
  color: #C9C9CF;
  margin: 10px 0 14px;
}}
.tw-lap-grid span b,
.tw-lap-grid div b {{
  color: #8B8B94;
  font-family: 'Geist Mono', monospace;
  font-size: 11px;
  display: block;
  text-transform: uppercase;
}}

/* ---------- premium AI thinking pill (border beam + text shimmer) ---------- */
@keyframes tw-border-flow {{
  0% {{ background-position: 0% 50%, 0% 50%; }}
  100% {{ background-position: 0% 50%, 200% 50%; }}
}}
@keyframes tw-text-shimmer {{
  0% {{ background-position: 100% 50%; }}
  100% {{ background-position: -100% 50%; }}
}}
@keyframes tw-spark-breathe {{
  0%, 100% {{ transform: scale(1); opacity: 1; filter: drop-shadow(0 0 6px var(--tw-glow)); }}
  50% {{ transform: scale(0.84); opacity: 0.55; filter: drop-shadow(0 0 2px var(--tw-glow)); }}
}}
@keyframes tw-dot-wave {{
  0%, 80%, 100% {{ opacity: 0.25; transform: scale(0.85); }}
  40% {{ opacity: 1; transform: scale(1.15); }}
}}
.tw-thinking-card {{
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 13px 18px;
  margin: 6px 0;
  max-width: 540px;
  border-radius: 14px;
  border: 1px solid transparent;
  background:
    linear-gradient(180deg, #16161B, #101014) padding-box,
    linear-gradient(
      90deg,
      rgba(255, 255, 255, 0.08) 0%,
      rgba(184, 242, 90, 0.78) 25%,
      rgba(103, 232, 249, 0.68) 50%,
      rgba(184, 242, 90, 0.78) 75%,
      rgba(255, 255, 255, 0.08) 100%
    ) border-box;
  background-size: 100% 100%, 200% 100%;
  animation: tw-border-flow 2.8s linear infinite;
  box-shadow: 0 8px 30px rgba(0, 0, 0, 0.45), 0 0 22px rgba({RGB}, 0.08);
}}
.tw-thinking-title {{
  display: flex;
  align-items: center;
  gap: 11px;
  min-width: 0;
}}
.tw-thinking-spark {{
  width: 16px !important;
  height: 16px !important;
  min-width: 16px !important;
  flex-shrink: 0;
  fill: var(--tw-accent);
  animation: tw-spark-breathe 1.8s ease-in-out infinite;
}}
.tw-thinking-text {{
  font-size: 14px;
  font-weight: 500;
  letter-spacing: -0.01em;
  background: linear-gradient(
    90deg,
    #8B8B94 0%,
    #8B8B94 34%,
    #FFFFFF 49%,
    var(--tw-accent) 56%,
    #8B8B94 70%,
    #8B8B94 100%
  );
  background-size: 260% 100%;
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
  animation: tw-text-shimmer 2.2s ease-in-out infinite;
}}
.tw-thinking-dots {{
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}}
.tw-thinking-dots span {{
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: var(--tw-accent);
  animation: tw-dot-wave 1.4s ease-in-out infinite;
}}
.tw-thinking-dots span:nth-child(2) {{ animation-delay: 0.18s; }}
.tw-thinking-dots span:nth-child(3) {{ animation-delay: 0.36s; }}

.tw-table-wrap {{
  width: 100%;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
  border-radius: 16px;
}}

/* ---------- mobile-first responsive polish ---------- */
@media (max-width: 860px) {{
  [data-testid="stHeader"] {{ background: var(--tw-bg) !important; }}
  .block-container {{
    padding-top: 4.5rem !important;
    padding-left: 1rem !important;
    padding-right: 1rem !important;
  }}
  .tw-hero {{ padding: 18px 0 4px; gap: 14px; }}
  .tw-hero h1 {{ font-size: 42px !important; }}
  .tw-sub {{ font-size: 15px; }}
  .st-key-tw_cta {{ padding: 36px 20px 32px; border-radius: 20px; }}
  .st-key-tw_cta h2 {{ font-size: 32px !important; }}
  [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"] {{
    max-width: 88% !important;
    padding: 10px 14px !important;
  }}
  [data-testid="stButtonGroup"] > div {{
    flex-wrap: wrap !important;
  }}
  [data-testid="stTextInput"] input,
  [data-testid="stChatInput"] textarea {{
    font-size: 16px !important;
  }}
  .tw-thinking-card {{
    max-width: 100%;
    padding: 11px 14px;
  }}
  .tw-thinking-text {{ font-size: 13px; }}
  .tw-lap-card {{ padding: 16px; }}
  [data-testid="stChatMessageContent"] th,
  [data-testid="stChatMessageContent"] td {{
    padding: 8px 10px;
    font-size: 12px;
  }}
}}

@media (max-width: 520px) {{
  .tw-hero h1 {{ font-size: 34px !important; }}
  .tw-empty h2 {{ font-size: 24px !important; }}
  .tw-lap-grid {{ grid-template-columns: 1fr; }}
  .tw-lap-title {{ font-size: 15px; }}
  .tw-lap-price {{ font-size: 18px; }}
}}
"""


def logo(size: str = "") -> str:
    return f'<div class="tw-logo"><span class="tw-logo-mark">{LOGO_SVG}</span>TechWise</div>'


def check_icon(color: str = ACCENT) -> str:
    return (f'<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="{color}" '
            'stroke-width="2.8" aria-hidden="true"><path d="M5 12l5 5L20 7"/></svg>')