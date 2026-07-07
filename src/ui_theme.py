# -*- coding: utf-8 -*-
"""
UI 테마 모듈 — 참고 저장소(heeso0908/ai-process-copilot)의 디자인 토큰/레이아웃을
Streamlit으로 재구현한다.

- 디자인 토큰: styles.css 의 oklch 값을 sRGB hex로 변환한 것 (다크 네이비 사이드바,
  화이트 카드 + 연회색 surface, 브랜드 블루, success/warning/danger 상태색, radius 12px)
- 레이아웃 컴포넌트: 페이지 헤더(eyebrow/제목/설명), KPI 카드, risk 배지, 히어로,
  서비스 플로우 스텝 카드 등을 HTML/CSS로 재현
"""

import streamlit as st

# ---------------------------------------------------------------------------
# 디자인 토큰 (참고 저장소 styles.css → hex 변환)
# ---------------------------------------------------------------------------
T = {
    "background": "#f8fafd",
    "surface": "#f2f5f9",
    "card": "#ffffff",
    "foreground": "#0e1624",
    "navy": "#0f1b2d",
    "brand": "#1570d1",
    "brand_soft": "#deedff",
    "muted": "#eff2f6",
    "muted_fg": "#575e69",
    "success": "#24a965",
    "warning": "#ed990e",
    "danger": "#ee343b",
    "border": "#dde2e8",
    "chart2": "#00b0d6",
    "sidebar": "#0c1626",
    "sidebar_fg": "#ced9e5",
    "sidebar_accent": "#1b273a",
    "warning_text": "#8a3b00",
    "success_text": "#005226",
    "radius": "12px",
}

# Plotly 차트용 팔레트
CHART_SEQ = [T["brand"], T["chart2"], T["success"], T["warning"], T["danger"], "#7c6ee6"]
RISK_COLORS = {"High": T["danger"], "Medium": T["warning"], "Low": T["success"]}


def inject_css():
    """앱 전역 CSS 주입. set_page_config 직후 1회 호출한다."""
    st.markdown(f"""
<style>
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css');
@import url('https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css');

/* ---------- 전역 ---------- */
html, body, .stApp, [data-testid="stAppViewContainer"] {{
    background-color: {T['surface']} !important;
    color: {T['foreground']};
    font-family: "Pretendard", "Inter", ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
    -webkit-font-smoothing: antialiased;
}}
[data-testid="stHeader"] {{ background: transparent; }}
h1, h2, h3, h4, h5 {{ letter-spacing: -0.02em; color: {T['foreground']}; }}

/* ---------- 사이드바 (다크 네이비) ---------- */
[data-testid="stSidebar"] {{
    background-color: {T['sidebar']} !important;
    border-right: 1px solid #1e2735;
}}
[data-testid="stSidebar"] * {{ color: {T['sidebar_fg']}; }}
[data-testid="stSidebar"] hr {{ border-color: #1e2735; }}

/* 라디오 → 내비게이션 메뉴처럼 */
[data-testid="stSidebar"] label[data-baseweb="radio"] > div:first-child {{ display: none; }}
[data-testid="stSidebar"] label[data-baseweb="radio"] {{
    display: flex; width: 100%;
    padding: 8px 12px; margin: 1px 0;
    border-radius: 8px;
    font-size: 0.875rem;
    color: rgba(206,217,229,0.8);
    transition: background .15s;
    cursor: pointer;
}}
[data-testid="stSidebar"] label[data-baseweb="radio"]:hover {{
    background: rgba(27,39,58,0.6);
}}
[data-testid="stSidebar"] label[data-baseweb="radio"]:has(input:checked) {{
    background: {T['sidebar_accent']};
}}
[data-testid="stSidebar"] label[data-baseweb="radio"]:has(input:checked) p {{
    color: #ffffff; font-weight: 600;
}}

/* 사이드바 로고 블록 / Copilot Notice */
.sb-logo {{ display:flex; align-items:center; gap:10px; padding: 4px 4px 14px 4px;
            border-bottom:1px solid #1e2735; margin-bottom:10px; }}
.sb-logo .mark {{ width:36px; height:36px; border-radius:10px; background:{T['brand']};
                  display:grid; place-items:center; font-size:17px; color:#ffffff; }}
.sb-logo .t1 {{ font-size:0.875rem; font-weight:600; color:#fff; line-height:1.2; }}
.sb-logo .t2 {{ font-size:11px; color:rgba(206,217,229,0.6); }}
.sb-section {{ font-size:10px; font-weight:600; text-transform:uppercase; letter-spacing:0.08em;
               color:rgba(206,217,229,0.5); padding: 2px 4px 6px 4px; }}
.sb-notice {{ background:rgba(27,39,58,0.6); border-radius:10px; padding:12px; margin-top:8px; }}
.sb-notice .n1 {{ font-size:11px; font-weight:600; color:rgba(255,255,255,0.9); }}
.sb-notice .n2 {{ font-size:11px; line-height:1.6; color:rgba(206,217,229,0.7); margin-top:4px; }}

/* ---------- 페이지 헤더 ---------- */
.page-topbar {{ display:flex; align-items:center; gap:10px; font-size:0.8rem;
                color:{T['muted_fg']}; padding-bottom:10px; }}
.page-topbar b {{ color:{T['foreground']}; font-weight:600; }}
.live-badge {{ margin-left:auto; display:inline-flex; align-items:center; gap:6px;
               border:1px solid {T['border']}; background:{T['background']};
               border-radius:999px; padding:3px 10px; font-size:11px; color:{T['muted_fg']}; }}
.live-badge .dot {{ width:6px; height:6px; border-radius:999px; background:{T['success']}; }}
.page-header {{ background:{T['card']}; border:1px solid {T['border']};
                border-radius:{T['radius']}; padding:20px 24px; margin-bottom:20px; }}
.page-header .eyebrow {{ font-size:11px; font-weight:600; text-transform:uppercase;
                         letter-spacing:0.08em; color:{T['brand']}; margin-bottom:5px; }}
.page-header h1 {{ font-size:1.5rem; font-weight:600; margin:0; padding:0; }}
.page-header p {{ font-size:0.875rem; color:{T['muted_fg']}; margin:6px 0 0 0; max-width:64rem; }}

/* ---------- KPI 카드 ---------- */
.kpi-grid {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(160px, 1fr));
             gap:12px; margin-bottom:4px; }}
.kpi-card {{ background:{T['card']}; border:1px solid {T['border']};
             border-radius:{T['radius']}; padding:16px; }}
.kpi-card .k-label {{ font-size:11px; font-weight:500; color:{T['muted_fg']}; }}
.kpi-card .k-row {{ display:flex; align-items:baseline; justify-content:space-between;
                    gap:8px; margin-top:8px; }}
.kpi-card .k-value {{ font-size:1.5rem; font-weight:600; letter-spacing:-0.02em; }}
.kpi-card .k-delta {{ font-size:11px; font-weight:500; }}
.kpi-card .k-hint {{ font-size:10px; color:rgba(87,94,105,0.8); margin-top:4px; }}
.tone-danger {{ color:{T['danger']}; }} .tone-warning {{ color:{T['warning_text']}; }}
.tone-success {{ color:{T['success_text']}; }} .tone-brand {{ color:{T['brand']}; }}
.tone-muted {{ color:{T['muted_fg']}; }}

/* ---------- 카드 (bordered container) ---------- */
[data-testid="stVerticalBlockBorderWrapper"] {{
    background:{T['card']};
    border:1px solid {T['border']} !important;
    border-radius:{T['radius']} !important;
}}
.card-title {{ font-size:0.875rem; font-weight:600; margin:0; }}
.card-sub {{ font-size:11px; color:{T['muted_fg']}; margin-top:2px; }}

/* ---------- Risk 배지 ---------- */
.risk-badge {{ display:inline-flex; align-items:center; gap:5px; border-radius:999px;
               padding:2px 9px; font-size:11px; font-weight:500; }}
.risk-badge .dot {{ width:6px; height:6px; border-radius:999px; background:currentColor; }}
.risk-high {{ background:#fde4e5; color:{T['danger']}; border:1px solid #f9b6b9; }}
.risk-medium {{ background:#fdf0d8; color:{T['warning_text']}; border:1px solid #f7d492; }}
.risk-low {{ background:#dff3e8; color:{T['success_text']}; border:1px solid #a9dfc3; }}

/* ---------- 홈 히어로 / 밸류 카드 / 플로우 ---------- */
.hero {{ background:linear-gradient(180deg, {T['card']} 0%, {T['surface']} 100%);
         border:1px solid {T['border']}; border-radius:16px; padding:40px 32px 32px; }}
.hero .pill {{ display:inline-flex; align-items:center; gap:8px; border:1px solid {T['border']};
               background:{T['card']}; border-radius:999px; padding:4px 12px;
               font-size:12px; color:{T['muted_fg']}; }}
.hero .pill .dot {{ width:6px; height:6px; border-radius:999px; background:{T['brand']}; }}
.hero h1 {{ font-size:2.6rem; font-weight:650; margin:16px 0 0 0; letter-spacing:-0.03em; }}
.hero .sub {{ font-size:1.05rem; font-weight:500; color:rgba(15,27,45,0.8); margin-top:10px; }}
.hero .desc {{ font-size:0.9rem; line-height:1.7; color:{T['muted_fg']};
               max-width:48rem; margin-top:16px; }}
.hero .desc b {{ color:{T['foreground']}; font-weight:600; }}

.value-grid {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(220px,1fr));
               gap:16px; margin-top:16px; }}
.value-card {{ background:{T['card']}; border:1px solid {T['border']};
               border-radius:16px; padding:24px; }}
.value-card .icon {{ width:40px; height:40px; border-radius:10px; background:{T['brand_soft']};
                     color:{T['brand']}; display:grid; place-items:center; font-size:19px; }}
.value-card h3 {{ font-size:1rem; font-weight:600; margin:14px 0 0 0; }}
.value-card p {{ font-size:0.85rem; line-height:1.65; color:{T['muted_fg']}; margin-top:8px; }}

.flow-grid {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(140px,1fr));
              gap:12px; margin-top:16px; }}
.flow-step {{ background:{T['surface']}; border:1px solid {T['border']};
              border-radius:{T['radius']}; padding:16px; }}
.flow-step .top {{ display:flex; align-items:center; justify-content:space-between; }}
.flow-step .icon {{ width:32px; height:32px; border-radius:8px; background:{T['navy']};
                    color:#fff; display:grid; place-items:center; font-size:15px; }}
.flow-step .num {{ font-size:10px; font-weight:600; color:{T['muted_fg']}; }}
.flow-step .label {{ font-size:0.875rem; font-weight:500; margin-top:12px; }}

.note-grid {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(220px,1fr));
              gap:12px; margin-top:24px; }}
.note-card {{ display:flex; gap:10px; background:{T['surface']}; border:1px solid {T['border']};
              border-radius:{T['radius']}; padding:16px; }}
.note-card .ic {{ color:{T['brand']}; font-size:14px; }}
.note-card p {{ font-size:12px; line-height:1.65; color:{T['muted_fg']}; margin:0; }}

/* ---------- 위젯 폴리싱 ---------- */
.stButton > button[kind="primary"] {{
    background:{T['navy']}; border:none; border-radius:8px; font-weight:500;
}}
.stButton > button[kind="primary"]:hover {{ background:#1a2b47; }}
.stButton > button[kind="secondary"], .stDownloadButton > button {{
    background:{T['card']}; border:1px solid {T['border']}; border-radius:8px; font-weight:500;
}}
.stProgress > div > div > div > div {{ background:{T['brand']}; }}
[data-testid="stMetricValue"] {{ font-size:1.5rem; font-weight:600; letter-spacing:-0.02em; }}
[data-testid="stMetricLabel"] p {{ font-size:11px; color:{T['muted_fg']}; }}
[data-testid="stExpander"] details {{ border-radius:{T['radius']}; border-color:{T['border']}; }}

/* 불량 유형 progress 리스트 */
.dtype-row {{ margin-bottom:10px; }}
.dtype-row .head {{ display:flex; justify-content:space-between; font-size:11px; margin-bottom:4px; }}
.dtype-row .head .n {{ font-weight:500; color:{T['foreground']}; }}
.dtype-row .head .v {{ color:{T['muted_fg']}; }}
.dtype-row .bar {{ height:6px; border-radius:999px; background:{T['muted']}; overflow:hidden; }}
.dtype-row .bar > div {{ height:100%; border-radius:999px; }}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# 레이아웃 컴포넌트
# ---------------------------------------------------------------------------
def sidebar_brand():
    """사이드바 상단 로고 블록."""
    st.markdown("""
<div class="sb-logo">
  <div class="mark"><i class="bi bi-cpu"></i></div>
  <div><div class="t1">AI Process Copilot</div>
  <div class="t2">Final Cleaning · Surface</div></div>
</div>
<div class="sb-section">메뉴</div>
""", unsafe_allow_html=True)


def sidebar_notice():
    """사이드바 하단 Copilot Notice 박스."""
    st.markdown("""
<div class="sb-notice">
  <div class="n1">Copilot Notice</div>
  <div class="n2">AI는 판단을 대신하지 않습니다. 확인 근거와 다음 액션을 정리합니다.</div>
</div>
<div class="sb-notice" style="margin-top:8px;">
  <div class="n2">위험도: <span style="color:#ee6b70;">High</span> ·
  <span style="color:#edb14e;">Medium</span> · <span style="color:#5cc78f;">Low</span></div>
</div>
""", unsafe_allow_html=True)


def page_header(eyebrow: str, title: str, description: str = ""):
    """페이지 상단: workspace 브레드크럼 + eyebrow/제목/설명 헤더."""
    st.markdown(f"""
<div class="page-topbar">Workspace / <b>Fab-A · Final Cleaning</b>
  <span class="live-badge"><span class="dot"></span>Live · 데모 데이터</span></div>
<div class="page-header">
  <div class="eyebrow">{eyebrow}</div>
  <h1>{title}</h1>
  {f'<p>{description}</p>' if description else ''}
</div>
""", unsafe_allow_html=True)


def kpi_row(items: list[dict]):
    """KPI 카드 행. items: [{label, value, delta, tone, hint}] (delta/tone/hint 선택)."""
    cards = []
    for it in items:
        delta = (f'<span class="k-delta tone-{it.get("tone", "muted")}">{it["delta"]}</span>'
                 if it.get("delta") else "")
        hint = f'<div class="k-hint">{it["hint"]}</div>' if it.get("hint") else ""
        cards.append(
            f'<div class="kpi-card"><div class="k-label">{it["label"]}</div>'
            f'<div class="k-row"><span class="k-value">{it["value"]}</span>{delta}</div>{hint}</div>')
    st.markdown(f'<div class="kpi-grid">{"".join(cards)}</div>', unsafe_allow_html=True)


def risk_badge(level: str) -> str:
    """High/Medium/Low pill 배지 HTML을 반환한다."""
    cls = {"High": "risk-high", "Medium": "risk-medium", "Low": "risk-low"}.get(level, "risk-low")
    return f'<span class="risk-badge {cls}"><span class="dot"></span>{level}</span>'


def card_title(title: str, sub: str = ""):
    """카드 내부 제목 + 작은 설명."""
    st.markdown(f'<div class="card-title">{title}</div>'
                + (f'<div class="card-sub">{sub}</div>' if sub else ""),
                unsafe_allow_html=True)
