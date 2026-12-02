"""Presentation helpers. No access to the database or authentication."""
import html
import streamlit as st

CSS = '''<style>
:root { --rg-accent:#0f766e; --rg-muted:#64748b; }
.block-container {max-width:1240px;padding-top:2.2rem;padding-bottom:3rem;}
[data-testid="stSidebar"] .block-container {padding-top:1.4rem;}
[data-testid="stSidebar"] {border-right:1px solid rgba(100,116,139,.18);}
.rg-brand {display:flex;align-items:center;gap:12px;margin:0 0 1.2rem;}
.rg-logo {display:grid;place-items:center;width:44px;height:44px;border-radius:14px;background:#0f766e;color:white;font-size:20px;font-weight:800;letter-spacing:-1px;flex:none;}
.rg-brand strong {font-size:1.03rem;display:block;letter-spacing:-.02em;}
.rg-brand small {font-size:.75rem;color:#64748b;display:block;}
.rg-hero {background:linear-gradient(115deg,#102f3b 0%,#125b59 100%);border-radius:20px;padding:30px 32px;color:#fff;margin-bottom:1.4rem;box-shadow:0 8px 24px rgba(15,49,59,.13);}
.rg-eyebrow {font-size:.72rem;text-transform:uppercase;letter-spacing:.15em;font-weight:700;color:#a7f3d0;margin-bottom:10px;}
.rg-hero h1 {font-size:clamp(1.7rem,4vw,2.65rem);line-height:1.14;margin:0 0 10px;color:white;letter-spacing:-.045em;font-weight:750;}
.rg-hero p {font-size:.98rem;color:#d8f2ee;margin:0;line-height:1.55;max-width:700px;}
.rg-kicker {font-size:.72rem;font-weight:700;text-transform:uppercase;letter-spacing:.12em;color:#0f766e;margin-bottom:4px;}
.rg-section {font-size:1.25rem;font-weight:750;letter-spacing:-.025em;margin:12px 0 4px;}
.rg-feature {display:flex;align-items:center;gap:14px;padding:16px 0;border-bottom:1px solid rgba(100,116,139,.18);}.rg-feature-icon {display:grid;place-items:center;background:#d9f4ee;color:#0f766e;font-weight:800;width:42px;height:42px;border-radius:12px;flex:none;}.rg-feature strong {font-size:1rem;}.rg-feature p{margin:3px 0 0;font-size:.88rem;opacity:.8;}
.rg-chip {display:inline-block;border-radius:99px;padding:4px 10px;font-size:.72rem;font-weight:700;background:#e2e8f0;color:#334155;margin:3px 0 8px;}
.rg-chip.green {background:#dcfce7;color:#166534;}.rg-chip.amber {background:#fef3c7;color:#92400e;}.rg-chip.blue {background:#dbeafe;color:#1e40af;}.rg-chip.red {background:#fee2e2;color:#991b1b;}
.rg-empty {border:1px dashed #94a3b8;border-radius:16px;text-align:center;padding:26px 16px;margin:10px 0 16px;}
.rg-empty strong {display:block;font-size:1.15rem;margin-bottom:6px;}.rg-empty p {margin:0;font-size:.91rem;opacity:.8;}
[data-testid="stMetric"] {border:1px solid rgba(100,116,139,.22);border-radius:16px;padding:18px 19px;min-height:116px;box-shadow:0 2px 5px rgba(15,23,42,.035);}
[data-testid="stMetricValue"] {font-weight:750;letter-spacing:-.045em;}
[data-testid="stMetricLabel"] {font-weight:600;}
[data-testid="stForm"] {border-radius:16px;padding:20px;}
[data-testid="stExpander"] {border-radius:13px;}
[data-testid="stChatMessage"] {border:1px solid rgba(100,116,139,.15);border-radius:14px;padding:14px;}
[data-testid="stTabs"] [role="tablist"] {gap:12px;border-bottom:1px solid rgba(100,116,139,.18);margin-bottom:14px;}
[data-testid="stTabs"] button[role="tab"] {padding:10px 5px;font-weight:600;}
.stButton button,.stFormSubmitButton button {border-radius:10px;min-height:42px;font-weight:600;}
[data-testid="stTextInput"] input,[data-testid="stTextArea"] textarea {border-radius:9px;}
@media(max-width:640px){.block-container{padding-top:1.2rem;padding-left:1rem;padding-right:1rem;}.rg-hero{padding:22px 20px;}.rg-hero h1{font-size:1.85rem;}[data-testid="stMetric"]{padding:12px;min-height:95px;}}
</style>'''

STATUS = {'submitted':('Received','blue'),'processing':('Processing','blue'),'pending_approval':('Awaiting staff review','amber'),'acknowledged':('Acknowledged · Open','blue'),'completed':('Completed','green'),'escalated':('Escalated · Open','amber'),'failed':('Needs attention','red')}

def apply():
    st.markdown(CSS,unsafe_allow_html=True)

def brand():
    st.markdown('<div class="rg-brand"><div class="rg-logo">RG</div><div><strong>Riverside Gadgets</strong><small>AI SUPPORT DESK</small></div></div>',unsafe_allow_html=True)

def hero(kicker,title,description):
    st.markdown(f'<div class="rg-hero"><div class="rg-eyebrow">{html.escape(kicker)}</div><h1>{html.escape(title)}</h1><p>{html.escape(description)}</p></div>',unsafe_allow_html=True)

def section(title, kicker=''):
    st.markdown(f'<div class="rg-kicker">{html.escape(kicker)}</div><div class="rg-section">{html.escape(title)}</div>',unsafe_allow_html=True)

def status_label(status):
    return STATUS.get(status,(str(status or 'Unknown').replace('_',' ').title(),''))[0]

def status_chip(status):
    label, color=STATUS.get(status,(str(status or 'Unknown'),''))
    st.markdown(f'<span class="rg-chip {color}">{html.escape(label)}</span>',unsafe_allow_html=True)

def empty(title,description):
    st.markdown(f'<div class="rg-empty"><strong>{html.escape(title)}</strong><p>{html.escape(description)}</p></div>',unsafe_allow_html=True)


def plain(value):
    # Escape all dynamic text before inserting it into HTML.
    st.markdown('<div style="white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.6">'+html.escape(str(value or ''))+'</div>',unsafe_allow_html=True)

def login_features():
    st.markdown('''<div class="rg-feature"><div class="rg-feature-icon">01</div><div><strong>AI-powered assistance</strong><p>Ask a question or report an order issue.</p></div></div>
    <div class="rg-feature"><div class="rg-feature-icon">02</div><div><strong>Track your requests</strong><p>See the latest status and previous responses.</p></div></div>
    <div class="rg-feature"><div class="rg-feature-icon">03</div><div><strong>Human support when needed</strong><p>Important cases are routed to staff for review.</p></div></div>''',unsafe_allow_html=True)
