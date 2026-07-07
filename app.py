# -*- coding: utf-8 -*-
"""
AI Process Copilot
반도체 Final Cleaning & Surface Inspection 공정 이상 대응 Copilot (Streamlit MVP)

실행: streamlit run app.py
외부 API Key 없이 로컬에서 바로 동작한다. (규칙 기반 분석 + 템플릿 생성)
"""

import os

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from streamlit_option_menu import option_menu

from src.data_generator import SPEC, ensure_data_files
from src.risk_scoring import add_risk_scores, is_high_risk, lot_summary_sentence
from src.root_cause_analysis import analyze_lot
from src.checklist_generator import generate_checklist
from src.case_search import search_similar_cases, register_case
from src.anomaly_detection import add_ml_anomaly
from src.disposition import add_disposition
from src.ui_theme import (T, CHART_SEQ, RISK_COLORS, inject_css, sidebar_brand,
                          sidebar_notice, page_header, kpi_row, risk_badge, card_title)
from src.report_generator import generate_report

# ---------------------------------------------------------------------------
# 기본 설정
# ---------------------------------------------------------------------------
st.set_page_config(page_title="AI Process Copilot", page_icon="🧭", layout="wide")
inject_css()  # 참고 저장소 디자인 토큰 기반 전역 스타일

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT, "data")
REPORT_DIR = os.path.join(ROOT, "output", "reports")
os.makedirs(REPORT_DIR, exist_ok=True)

REQUIRED_COLUMNS = [
    "date", "lot_id", "process_stage", "equipment_id", "product_type", "carrier_id",
    "rinse_time_sec", "bath_temp", "chemical_concentration", "di_water_resistivity",
    "filter_usage_hours", "flow_rate", "spin_dry_rpm", "drying_time_sec",
    "inspection_tool", "defect_type", "defect_count", "defect_rate",
    "rework_required", "alarm_count",
]
OPTIONAL_COLUMNS = ["operator_memo", "action_taken", "root_cause_label"]

COLUMN_DESC = {
    "date": "처리 일자", "lot_id": "Lot 식별자", "process_stage": "공정 단계",
    "equipment_id": "세정 설비 ID", "product_type": "제품 유형", "carrier_id": "Carrier ID",
    "rinse_time_sec": "린스 시간(초)", "bath_temp": "Bath 온도(℃, 기준 23~27)",
    "chemical_concentration": "약액 농도(기준 0.95~1.05)",
    "di_water_resistivity": "DI Water 비저항(MΩ·cm, 기준 17.5 이상)",
    "filter_usage_hours": "Filter 사용 시간(기준 120시간 이하)",
    "flow_rate": "유량(LPM, 기준 45~55)", "spin_dry_rpm": "Spin Dry 회전수(기준 2800~3200)",
    "drying_time_sec": "건조 시간(초, 기준 55 이상)", "inspection_tool": "표면 검사 장비 ID",
    "defect_type": "불량 유형", "defect_count": "불량 수량", "defect_rate": "불량률",
    "rework_required": "재작업 필요 여부", "alarm_count": "알람 발생 횟수",
    "operator_memo": "작업자 메모", "action_taken": "수행 조치", "root_cause_label": "원인 라벨(학습/검증용)",
}

# 차트 색상 (참고 저장소 디자인 토큰)
C_BLUE, C_AQUA, C_YELLOW, C_RED = T["brand"], T["chart2"], T["warning"], T["danger"]


# ---------------------------------------------------------------------------
# 데이터 로딩
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def load_sample_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    """샘플 데이터를 로드한다. 파일이 없으면 자동 생성한다."""
    process_path, cases_path = ensure_data_files(DATA_DIR)
    return pd.read_csv(process_path), pd.read_csv(cases_path)


def validate_uploaded(df: pd.DataFrame) -> list[str]:
    """업로드 데이터의 필수 컬럼 누락 목록을 반환한다."""
    return [c for c in REQUIRED_COLUMNS if c not in df.columns]


def get_active_data() -> pd.DataFrame:
    """업로드 데이터가 있으면 그것을, 없으면 샘플 데이터를 반환한다 (risk score 포함)."""
    sample_df, _ = load_sample_data()
    base = st.session_state.get("uploaded_df", None)
    df = base if base is not None else sample_df
    # 규칙 기반 Risk Score + ML(IsolationForest) 이상 탐지를 병행 적용
    return add_disposition(add_ml_anomaly(add_risk_scores(df)))


def style_fig(fig: go.Figure) -> go.Figure:
    """차트 공통 스타일: 여백 최소화, 배경 투명, 그리드 절제."""
    fig.update_layout(
        margin=dict(l=10, r=10, t=10, b=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Pretendard, Inter, system-ui, 'Segoe UI', sans-serif",
                  size=12, color=T["muted_fg"]),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        title_text="",
    )
    fig.update_xaxes(showgrid=False, linecolor=T["border"], tickfont=dict(size=11))
    fig.update_yaxes(gridcolor=T["border"], zeroline=False, showline=False,
                     tickfont=dict(size=11))
    return fig


DISPOSITION_TONE = {
    "정상 출하 (모니터링)": "success", "등급 하향 판매 검토": "brand",
    "재작업": "warning", "Scrap 검토": "danger",
}


def render_lot_header(row: pd.Series):
    """선택한 Lot의 핵심 정보를 상단에 요약 표시한다."""
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Lot", row["lot_id"])
    c2.metric("설비 / 검사장비", f"{row['equipment_id']} / {row['inspection_tool']}")
    c3.metric("불량 유형", row["defect_type"])
    c4.metric("불량 수량", f"{int(row['defect_count'])}건")
    c5.metric("Risk Score", f"{row['risk_score']:.0f}점 ({row['risk_level']})")
    c6.metric("처분 제안", row.get("disposition", "-"))
    if row.get("disposition") == "등급 하향 판매 검토":
        st.info(f"**처분 제안 근거**: {row['disposition_reason']}")


def lot_selector(df: pd.DataFrame, key: str) -> str:
    """High Risk Lot을 우선 노출하는 Lot 선택 위젯."""
    scored = df.sort_values("risk_score", ascending=False)
    options = scored["lot_id"].tolist()

    def fmt(lot):
        r = scored[scored["lot_id"] == lot].iloc[0]
        mark = "🔴" if r["risk_level"] == "High" else ("🟡" if r["risk_level"] == "Medium" else "🟢")
        return f"{mark} {lot} | {r['equipment_id']} | {r['defect_type']} | Risk {r['risk_score']:.0f}"

    default_lot = st.session_state.get("selected_lot")
    idx = options.index(default_lot) if default_lot in options else 0
    lot = st.selectbox("분석할 Lot 선택 (위험도 높은 순 정렬)", options, index=idx,
                       format_func=fmt, key=key)
    st.session_state["selected_lot"] = lot
    return lot


# ---------------------------------------------------------------------------
# 페이지 1: Home
# ---------------------------------------------------------------------------
def page_home():
    # 히어로 섹션
    st.markdown("""
<div class="hero">
  <span class="pill"><span class="dot"></span>제조 AX · Final Cleaning &amp; Surface Inspection</span>
  <h1>AI Process Copilot</h1>
  <div class="sub">Final Cleaning 공정 이상 대응을 돕는 제조 AX 서비스</div>
  <div class="desc">공정 데이터와 표면 검사 결과를 분석해 <b>원인 후보</b>, <b>확인 체크리스트</b>,
  <b>유사 사례</b>, <b>조치 보고서</b>를 제공합니다.
  AI가 판단을 대신하는 것이 아니라, 엔지니어가 더 빠르고 일관되게 판단할 수 있도록 돕습니다.<br><br>
  <b>AI와 함께, 인간의 가능성을 확장하다</b> — 신입 담당자도 숙련자처럼 빠르고 일관되게
  판단할 수 있도록 엔지니어의 문제 해결 역량을 확장합니다.</div>
</div>
""", unsafe_allow_html=True)

    # 3가지 핵심 가치 카드
    st.markdown("""
<div class="value-grid">
  <div class="value-card"><div class="icon"><i class="bi bi-shield-check"></i></div>
    <h3>이상 징후를 빠르게 발견</h3>
    <p>공정 데이터와 표면 검사 결과를 분석해 Lot별 위험도 점수(0~100)와 함께 High Risk Lot을 자동 감지합니다.</p></div>
  <div class="value-card"><div class="icon"><i class="bi bi-graph-up-arrow"></i></div>
    <h3>원인 후보를 데이터 기반으로 정리</h3>
    <p>Filter, DI Water, Chemical, Carrier, 건조 조건, 검사 편차까지 근거 데이터와 함께 후보를 순위화합니다.</p></div>
  <div class="value-card"><div class="icon"><i class="bi bi-file-earmark-text"></i></div>
    <h3>조치 보고서를 자동 생성</h3>
    <p>현상, 근거, 조치, 재발 방지까지 정리된 보고서 초안을 즉시 제공하고 다운로드할 수 있습니다.</p></div>
</div>
""", unsafe_allow_html=True)

    # 서비스 플로우 (STEP 카드)
    flow = [("bi-database", "공정 데이터 입력"), ("bi-shield-exclamation", "이상 Lot 탐지"),
            ("bi-diagram-3", "원인 후보 분석"), ("bi-check2-square", "체크리스트 생성"),
            ("bi-search", "유사 사례 검색"), ("bi-file-earmark-text", "보고서 생성")]
    steps = "".join(
        f'<div class="flow-step"><div class="top"><div class="icon"><i class="bi {ic}"></i></div>'
        f'<span class="num">STEP {i:02d}</span></div><div class="label">{lb}</div></div>'
        for i, (ic, lb) in enumerate(flow, 1))
    notes = "".join(
        f'<div class="note-card"><span class="ic"><i class="bi bi-people"></i></span><p>{t}</p></div>' for t in [
            "AI가 판단을 대신하지 않습니다. 확인해야 할 근거와 다음 액션을 정리합니다.",
            "신입 엔지니어도 같은 기준으로 공정 이상을 확인할 수 있습니다.",
            "공정 데이터, 검사 결과, 과거 사례를 연결해 대응 편차를 줄입니다.",
        ])
    st.markdown(f"""
<div style="background:{T['card']}; border:1px solid {T['border']}; border-radius:16px;
            padding:28px; margin-top:16px;">
  <div class="page-header" style="border:none; padding:0; margin:0; background:transparent;">
    <div class="eyebrow">Service Flow</div><h1 style="font-size:1.25rem;">서비스 흐름</h1>
    <p>공정 데이터에서 보고서까지 하나의 흐름으로 연결됩니다.</p>
  </div>
  <div class="flow-grid">{steps}</div>
  <div class="note-grid">{notes}</div>
</div>
""", unsafe_allow_html=True)

    # 대상 공정 5단계
    stages = [("1", "Pre-Rinse", "초기 헹굼"), ("2", "Chemical Cleaning", "약액 세정"),
              ("3", "DI Water Rinse", "초순수 린스"), ("4", "Spin Dry", "회전 건조"),
              ("5", "Final Surface Inspection", "표면 품질 검사")]
    stage_cards = "".join(
        f'<div class="flow-step"><div class="top"><div class="icon" style="background:{T["brand"]};">{n}</div></div>'
        f'<div class="label">{name}</div><div class="card-sub">{d}</div></div>'
        for n, name, d in stages)
    st.markdown(f"""
<div style="background:{T['card']}; border:1px solid {T['border']}; border-radius:16px;
            padding:28px; margin-top:16px;">
  <div class="page-header" style="border:none; padding:0; margin:0; background:transparent;">
    <div class="eyebrow">Target Process</div><h1 style="font-size:1.25rem;">대상 공정: Final Cleaning &amp; Surface Inspection</h1>
    <p>각 Lot은 Final Cleaning을 거쳐 표면 품질 검사를 받으며, 검사 결과(불량 유형/수량/재작업 여부)가 기록됩니다.</p>
  </div>
  <div class="flow-grid">{stage_cards}</div>
</div>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# 페이지 2: 이상 알림 대시보드
# ---------------------------------------------------------------------------
def page_dashboard():
    df = get_active_data()
    high_mask = is_high_risk(df)
    page_header("Monitoring", "이상 알림 대시보드",
                "Final Cleaning & Surface Inspection 공정의 이상 징후와 High Risk Lot을 확인합니다.")

    # --- KPI 카드 ---
    kpi_row([
        {"label": "전체 Lot 수", "value": f"{len(df):,}", "hint": "분석 대상 전체 Lot"},
        {"label": "전체 불량 건수", "value": f"{int(df['defect_count'].sum()):,}", "hint": "defect_count 합계"},
        {"label": "평균 불량률", "value": f"{df['defect_rate'].mean()*100:.2f}%", "hint": "defect_rate 평균"},
        {"label": "재작업 필요 Lot", "value": f"{int(df['rework_required'].astype(bool).sum())}",
         "delta": "Rework", "tone": "warning", "hint": "rework_required = True"},
        {"label": "High Risk Lot", "value": f"{int(high_mask.sum())}",
         "delta": "확인 필요", "tone": "danger", "hint": "규칙 조건 + Risk 50점 이상"},
        {"label": "등급 하향 검토 후보", "value": f"{int((df['disposition'] == '등급 하향 판매 검토').sum())}",
         "delta": "수율 방어", "tone": "brand", "hint": "재작업 대신 하위 등급 출하로 구제 검토 가능"},
    ])
    st.write("")

    # --- 추이(영역차트) + 위험도 분포(도넛) ---
    c1, c2 = st.columns([2, 1])
    with c1, st.container(border=True):
        card_title("날짜별 Defect 추이", "전체 기간 · defect_count 합계")
        daily = df.groupby("date", as_index=False)["defect_count"].sum()
        fig = go.Figure(go.Scatter(
            x=daily["date"], y=daily["defect_count"], mode="lines",
            line=dict(color=C_BLUE, width=2), fill="tozeroy",
            fillcolor="rgba(21,112,209,0.18)"))
        fig.update_layout(height=260)
        st.plotly_chart(style_fig(fig), width="stretch")
        st.caption("최근 구간에서 불량이 급증하면 설비/자재 이상 신호일 수 있습니다.")
    with c2, st.container(border=True):
        card_title("위험도별 Lot 분포", "risk_level 기준")
        dist = df["risk_level"].value_counts().reindex(["High", "Medium", "Low"]).fillna(0)
        fig = go.Figure(go.Pie(
            labels=dist.index, values=dist.values, hole=0.62,
            marker=dict(colors=[RISK_COLORS[l] for l in dist.index]),
            textinfo="none"))
        fig.update_layout(height=220, showlegend=False)
        st.plotly_chart(style_fig(fig), width="stretch")
        legend = "".join(
            f'<span style="display:inline-flex;align-items:center;gap:5px;margin-right:14px;font-size:11px;">'
            f'<span style="width:8px;height:8px;border-radius:99px;background:{RISK_COLORS[l]};"></span>'
            f'<span style="color:{T["muted_fg"]};">{l}</span> <b>{int(v)}</b></span>'
            for l, v in dist.items())
        st.markdown(f'<div style="text-align:center;">{legend}</div>', unsafe_allow_html=True)

    # --- 설비별 불량률(임계 색상 바) + 불량 유형 비율(progress 리스트) ---
    c3, c4 = st.columns([2, 1])
    with c3, st.container(border=True):
        card_title("설비별 평균 Defect Rate", "단위: % · 임계 초과 설비는 경고색으로 표시")
        eq = df.groupby("equipment_id", as_index=False)["defect_rate"].mean()
        eq["pct"] = eq["defect_rate"] * 100
        hi, mid = eq["pct"].mean() * 1.5, eq["pct"].mean() * 1.15
        colors = [C_RED if p > hi else (C_YELLOW if p > mid else C_BLUE) for p in eq["pct"]]
        fig = go.Figure(go.Bar(x=eq["equipment_id"], y=eq["pct"],
                               marker=dict(color=colors, cornerradius=6)))
        fig.update_layout(height=260)
        st.plotly_chart(style_fig(fig), width="stretch")
        st.caption("특정 설비만 높다면 설비 상태 또는 해당 설비의 자재(Filter 등)를 확인하세요.")
    with c4, st.container(border=True):
        card_title("불량 유형별 비율", "전체 기간 누적")
        dt = (df[df["defect_type"] != "None"].groupby("defect_type")["defect_count"].sum()
              .sort_values(ascending=False))
        total = dt.sum() or 1
        rows = "".join(
            f'<div class="dtype-row"><div class="head"><span class="n">{name}</span>'
            f'<span class="v">{cnt/total*100:.1f}%</span></div>'
            f'<div class="bar"><div style="width:{cnt/total*100:.1f}%;'
            f'background:{CHART_SEQ[i % len(CHART_SEQ)]};"></div></div></div>'
            for i, (name, cnt) in enumerate(dt.items()))
        st.markdown(rows, unsafe_allow_html=True)
        st.caption("불량 유형은 원인 계통(세정/린스/건조/검사)을 좁히는 첫 단서입니다.")

    # --- 공정 조건 vs 불량률 산점도 ---
    with st.container(border=True):
        card_title("공정 조건별 이상 발생 분포", "점선은 관리 기준입니다. 기준 밖에서 불량률이 높으면 해당 조건이 유력한 원인 후보입니다.")
        param = st.selectbox("공정 조건 선택", [
            "filter_usage_hours", "bath_temp", "chemical_concentration",
            "di_water_resistivity", "flow_rate", "spin_dry_rpm", "drying_time_sec"])
        plot_df = df.copy()
        plot_df["defect_rate_pct"] = plot_df["defect_rate"] * 100
        plot_df["구분"] = high_mask.map({True: "High Risk", False: "정상/저위험"})
        fig = px.scatter(plot_df, x=param, y="defect_rate_pct", color="구분",
                         color_discrete_map={"High Risk": C_RED, "정상/저위험": C_BLUE},
                         opacity=0.65)
        # 관리 기준선 표시
        if param == "filter_usage_hours":
            fig.add_vline(x=SPEC["filter_usage_hours_max"], line_dash="dash", line_color=C_YELLOW,
                          annotation_text="기준 120h")
        elif param == "di_water_resistivity":
            fig.add_vline(x=SPEC["di_water_resistivity_min"], line_dash="dash", line_color=C_YELLOW,
                          annotation_text="기준 17.5")
        elif param == "drying_time_sec":
            fig.add_vline(x=SPEC["drying_time_sec_min"], line_dash="dash", line_color=C_YELLOW,
                          annotation_text="기준 55s")
        elif param in ("bath_temp", "chemical_concentration", "flow_rate", "spin_dry_rpm"):
            lo, hi = SPEC[param]
            fig.add_vline(x=lo, line_dash="dash", line_color=C_YELLOW)
            fig.add_vline(x=hi, line_dash="dash", line_color=C_YELLOW)
        st.plotly_chart(style_fig(fig), width="stretch")

    # --- High Risk Lot 테이블 ---
    with st.container(border=True):
        card_title("High Risk Lot",
                   "규칙 조건(불량률/알람/재작업/기준 이탈) 충족 + Risk Score 50점 이상인, 확인 우선순위가 높은 Lot만 선별합니다.")
        high_df = df[high_mask].sort_values("risk_score", ascending=False)
        if high_df.empty:
            st.success("현재 High Risk 조건에 해당하는 Lot이 없습니다.")
        else:
            show_cols = ["lot_id", "date", "equipment_id", "carrier_id", "inspection_tool",
                         "defect_type", "defect_count", "defect_rate", "alarm_count",
                         "rework_required", "risk_score", "ml_anomaly", "ml_anomaly_score",
                         "risk_level", "risk_reason"]
            st.dataframe(
                high_df[show_cols].style
                    .background_gradient(subset=["risk_score"], cmap="Reds")
                    .format({"defect_rate": "{:.2%}"}),
                width="stretch", height=320,
            )

            st.markdown('<i class="bi bi-chat-square-text"></i> **상위 High Risk Lot 한 줄 브리핑**',
                       unsafe_allow_html=True)
            for _, row in high_df.head(5).iterrows():
                st.markdown(f"""
<div style="display:flex; gap:10px; align-items:flex-start; border:1px solid {T['border']};
            border-left:3px solid {RISK_COLORS[row['risk_level']]}; border-radius:8px;
            padding:10px 14px; margin-bottom:8px; background:{T['background']};">
  <div style="min-width:170px;"><span style="font-family:ui-monospace,monospace; font-size:12px;
       font-weight:600;">{row['lot_id']}</span><br>{risk_badge(row['risk_level'])}
       <span style="font-size:11px; color:{T['muted_fg']};">Risk {row['risk_score']:.0f}</span></div>
  <div style="font-size:12.5px; color:{T['muted_fg']}; line-height:1.6;">{lot_summary_sentence(row, df)}</div>
</div>""", unsafe_allow_html=True)
            st.caption("한 줄 브리핑은 AI가 데이터 패턴에서 정리한 확인 포인트이며, 실제 원인 확정은 엔지니어의 확인이 필요합니다.")

    # --- ML 이상 탐지 (IsolationForest) ---
    with st.container(border=True):
        card_title("ML 이상 탐지 (IsolationForest)",
                   "규칙 기반 점수와 별개로, ML이 라벨 없이 '평소와 다른 공정 조건 조합'을 탐지해 규칙이 놓친 복합 이상 패턴을 교차 확인합니다.")
        ml_df = df[df["ml_anomaly"]].sort_values("ml_anomaly_score", ascending=False)
        only_ml = ml_df[~high_mask.loc[ml_df.index]]  # 규칙 High Risk에는 안 잡힌 ML 이상
        kpi_row([
            {"label": "ML 이상 탐지 Lot", "value": f"{len(ml_df)}", "hint": "IsolationForest 판정"},
            {"label": "규칙이 놓친 ML 이상 Lot", "value": f"{len(only_ml)}",
             "delta": "교차 확인 권장", "tone": "brand", "hint": "High Risk 목록에 없는 ML 이상"},
        ])
        if not only_ml.empty:
            st.markdown("**규칙 기반 High Risk에는 없지만 ML이 이상 패턴으로 본 Lot** — 원인 후보 분석에서 함께 확인해보세요.")
            st.dataframe(
                only_ml[["lot_id", "date", "equipment_id", "defect_type", "defect_count",
                         "defect_rate", "risk_score", "ml_anomaly_score"]]
                    .style.format({"defect_rate": "{:.2%}"}),
                width="stretch", height=220,
            )
        else:
            st.success("ML 이상 탐지 결과가 모두 규칙 기반 High Risk에 포함되어 있습니다. (놓친 패턴 없음)")


# ---------------------------------------------------------------------------
# 페이지 3: 원인 후보 분석
# ---------------------------------------------------------------------------
def page_root_cause():
    page_header("Analysis", "원인 후보 분석",
                "선택한 Lot의 공정 조건과 주변 Lot 패턴(동일 설비/Carrier/검사장비)을 분석해 원인 후보를 근거와 함께 제시합니다.")
    df = get_active_data()
    lot = lot_selector(df, "rc_lot")
    row = df[df["lot_id"] == lot].iloc[0]
    render_lot_header(row)
    st.divider()

    candidates = analyze_lot(df, lot)
    st.session_state["candidates"] = candidates

    st.markdown(f"### 원인 후보 {len(candidates)}건 (가능성 높은 순)")
    for i, c in enumerate(candidates, 1):
        score = c["가능성 점수"]
        icon = "🔴" if score >= 70 else ("🟡" if score >= 50 else "⚪")
        with st.expander(f"{icon} {i}순위 · {c['원인 후보']} — 가능성 {score}점", expanded=(i <= 2)):
            st.progress(score / 100)
            st.markdown(f"**판단 근거**: {c['판단 근거']}")
            st.markdown(f"**확인해야 할 데이터**: {c['확인해야 할 데이터']}")
            st.markdown(f"**우선 확인 액션**: {c['우선 확인 액션']}")

    st.info("가능성 점수는 규칙 기반 추정치입니다. 실제 원인 확정 전 반드시 '확인해야 할 데이터'를 직접 검증하세요. "
            "다음 단계로 **AI 대응 체크리스트** 메뉴에서 확인 절차를 진행할 수 있습니다.")


# ---------------------------------------------------------------------------
# 페이지 4: AI 대응 체크리스트
# ---------------------------------------------------------------------------
def page_checklist():
    page_header("Checklist", "AI 대응 체크리스트",
                "선택한 Lot의 실제 데이터 값이 반영된 확인 체크리스트입니다. 위에서부터 순서대로 확인하면 숙련자의 대응 순서를 따라갈 수 있습니다.")
    df = get_active_data()
    lot = lot_selector(df, "cl_lot")
    row = df[df["lot_id"] == lot].iloc[0]
    render_lot_header(row)
    st.divider()

    candidates = analyze_lot(df, lot)
    checklist = generate_checklist(row, candidates)
    st.session_state["checklist"] = checklist

    total, done = 0, 0
    for section, items in checklist:
        st.markdown(f"##### {section}")
        for j, item in enumerate(items):
            key = f"chk_{lot}_{section}_{j}"
            if st.checkbox(item, key=key):
                done += 1
            total += 1

    st.divider()
    st.progress(done / total if total else 0)
    st.markdown(f"**진행률: {done}/{total} 항목 완료**")
    if done == total and total > 0:
        st.success("모든 항목 확인 완료! '조치 보고서 자동 생성' 메뉴에서 보고서를 만들어 공유하세요.")


# ---------------------------------------------------------------------------
# 페이지 5: 유사 사례 검색
# ---------------------------------------------------------------------------
def page_case_search():
    page_header("Case Library", "유사 사례 검색",
                "과거 이상 대응 사례 중 현재 Lot과 유사한 사례를 찾아 조치 방향의 참고 자료로 제공합니다.")
    df = get_active_data()
    _, cases_df = load_sample_data()
    lot = lot_selector(df, "cs_lot")
    row = df[df["lot_id"] == lot].iloc[0]
    render_lot_header(row)
    st.divider()

    candidates = analyze_lot(df, lot)
    results = search_similar_cases(cases_df, row, candidates, top_k=3)

    st.markdown("### 유사도 상위 3개 사례")
    st.caption("유사도 산정 기준: 불량 유형 일치 +35 / 원인 후보 일치 +30 / 공정 단계 일치 +15 / 설비 일치 +10 / 검사 편차 이슈 일치 +10")

    for rank, res in enumerate(results, 1):
        case = res["case"]
        with st.container(border=True):
            c1, c2 = st.columns([3, 1])
            c1.markdown(f"#### {rank}. {case['case_title']}")
            c2.metric("유사도", f"{res['유사도']}점")
            st.caption(f"매칭 근거: {res['매칭 근거']}")
            st.markdown(f"- **주요 증상**: {case['symptoms']}")
            st.markdown(f"- **원인**: {case['root_cause']}")
            st.markdown(f"- **조치**: {case['actions']}")
            st.markdown(f"- **결과**: {case['result']}")
            st.info(f"**현재 Lot에 적용 가능한 시사점**: {res['시사점']}")

    with st.expander("전체 과거 사례 보기"):
        st.dataframe(cases_df, width="stretch")


# ---------------------------------------------------------------------------
# 페이지 6: 조치 보고서 자동 생성
# ---------------------------------------------------------------------------
def page_report():
    page_header("Report", "조치 보고서 자동 생성",
                "선택한 Lot의 분석 결과(원인 후보 + 체크리스트 + 유사 사례)를 하나의 보고서로 정리합니다.")
    df = get_active_data()
    _, cases_df = load_sample_data()
    lot = lot_selector(df, "rp_lot")
    row = df[df["lot_id"] == lot].iloc[0]
    render_lot_header(row)
    st.divider()

    if st.button("보고서 생성", type="primary"):
        with st.spinner("보고서 생성 중..."):
            candidates = analyze_lot(df, lot)
            checklist = generate_checklist(row, candidates)
            similar = search_similar_cases(cases_df, row, candidates, top_k=3)
            report_md = generate_report(df, row, candidates, checklist, similar)
            st.session_state["report_md"] = report_md
            st.session_state["report_lot"] = lot
            # output/reports 폴더에도 저장
            path = os.path.join(REPORT_DIR, f"report_{lot}.md")
            with open(path, "w", encoding="utf-8") as f:
                f.write(report_md)
            st.success(f"보고서가 생성되었습니다. (저장 위치: output/reports/report_{lot}.md)")

    if st.session_state.get("report_md") and st.session_state.get("report_lot") == lot:
        report_md = st.session_state["report_md"]
        st.download_button(
            "⬇️ Markdown 파일 다운로드", report_md,
            file_name=f"report_{lot}.md", mime="text/markdown", type="secondary",
        )

        # --- 피드백 루프: 조치 확정 시 과거 사례 DB에 자동 등록 ---
        with st.expander("조치 확정 → 과거 사례 DB에 등록 (피드백 루프)"):
            st.caption("실제 수행한 조치와 결과를 입력하고 등록하면 past_cases.csv에 새 사례로 저장되어, "
                       "다음 유사 이슈 발생 시 '유사 사례 검색'에서 바로 활용됩니다.")
            candidates = analyze_lot(df, lot)
            top = candidates[0] if candidates else None
            with st.form(f"case_form_{lot}"):
                actions_in = st.text_area(
                    "수행한 조치", value=top["우선 확인 액션"] if top else "",
                    help="실제로 수행한 조치 내용을 정리해 입력하세요.")
                result_in = st.text_input("조치 결과", value="조치 후 재검사 통과 (예시를 실제 결과로 수정하세요)")
                lesson_in = st.text_input("교훈 (Lesson Learned)", value="")
                submitted = st.form_submit_button("사례 DB에 등록", type="primary")
            if submitted:
                if not actions_in.strip() or not result_in.strip():
                    st.error("'수행한 조치'와 '조치 결과'는 필수 입력입니다.")
                else:
                    cases_path = os.path.join(DATA_DIR, "past_cases.csv")
                    new_id = register_case(
                        cases_path, row, top, actions_in, result_in,
                        lesson_in or "사례 등록 시점 기준 교훈 미기재")
                    load_sample_data.clear()  # 사례 DB 갱신 → 유사 사례 검색에 즉시 반영
                    st.success(f"사례 {new_id}로 등록되었습니다. 이제 유사 사례 검색에서 이 사례가 함께 검색됩니다.")

        st.divider()
        st.markdown(report_md)


# ---------------------------------------------------------------------------
# 페이지 7: 데이터 업로드 / 샘플 데이터 확인
# ---------------------------------------------------------------------------
def page_data():
    page_header("Data", "데이터 업로드 / 샘플 데이터 확인",
                "CSV를 업로드하면 해당 데이터로 분석합니다. 업로드 데이터가 없으면 기본 샘플 데이터를 사용합니다.")

    uploaded = st.file_uploader("공정 데이터 CSV 업로드 (없으면 기본 샘플 데이터 사용)", type=["csv"])
    if uploaded is not None:
        try:
            up_df = pd.read_csv(uploaded)
        except Exception as e:
            st.error(f"CSV 파일을 읽는 중 오류가 발생했습니다: {e}\n"
                     f"UTF-8 인코딩의 쉼표 구분 CSV인지 확인해주세요.")
            up_df = None
        if up_df is not None:
            missing = [c for c in REQUIRED_COLUMNS if c not in up_df.columns]
            if missing:
                st.error("업로드한 CSV에 필수 컬럼이 누락되어 있어 분석에 사용할 수 없습니다.")
                st.markdown("**누락된 컬럼:** " + ", ".join(f"`{c}`" for c in missing))
                with st.expander("필수 컬럼 전체 목록과 설명 보기"):
                    st.table(pd.DataFrame(
                        [(c, COLUMN_DESC.get(c, "")) for c in REQUIRED_COLUMNS],
                        columns=["컬럼명", "설명"]))
                st.info("컬럼명을 맞춰 다시 업로드해주세요. 아래 샘플 데이터 형식을 참고하시면 됩니다.")
            else:
                st.session_state["uploaded_df"] = up_df
                st.session_state.pop("selected_lot", None)  # Lot 목록이 바뀌므로 선택 초기화
                st.success(f"업로드 완료! {len(up_df):,}행 데이터가 분석에 사용됩니다. "
                           "이제 모든 메뉴가 업로드한 데이터 기준으로 동작합니다.")

    if st.session_state.get("uploaded_df") is not None:
        if st.button("업로드 데이터 해제 (샘플 데이터로 복귀)"):
            st.session_state.pop("uploaded_df", None)
            st.session_state.pop("selected_lot", None)
            st.rerun()

    df = get_active_data()
    source = "업로드 데이터" if st.session_state.get("uploaded_df") is not None else "샘플 데이터 (data/sample_process_data.csv)"
    st.markdown(f"### 현재 분석 데이터: {source} — {len(df):,}행")

    tab1, tab2, tab3 = st.tabs(["데이터 미리보기", "컬럼 설명", "기본 통계량"])
    with tab1:
        st.dataframe(df.head(50), width="stretch")
    with tab2:
        st.table(pd.DataFrame(
            [(c, COLUMN_DESC.get(c, "-"), "필수" if c in REQUIRED_COLUMNS else "선택")
             for c in df.columns if c in COLUMN_DESC],
            columns=["컬럼명", "설명", "구분"]))
    with tab3:
        num_cols = df.select_dtypes("number").columns
        st.dataframe(df[num_cols].describe().T.round(3), width="stretch")
        st.caption("mean(평균), std(표준편차), min/max를 관리 기준과 비교해보면 데이터의 이상 구간을 빠르게 파악할 수 있습니다.")

    if st.button("샘플 데이터 재생성 (이상 패턴 새로 주입)"):
        ensure_data_files(DATA_DIR, force=True)
        load_sample_data.clear()
        st.session_state.pop("selected_lot", None)
        st.rerun()


# ---------------------------------------------------------------------------
# 사이드바 & 라우팅
# ---------------------------------------------------------------------------
# (메뉴명, Bootstrap Icons 아이콘명, 페이지 함수) — 아이콘명은 streamlit-option-menu가
# 내장한 Bootstrap Icons 세트 기준 (https://icons.getbootstrap.com/)
NAV = [
    ("Home / 서비스 소개", "house", page_home),
    ("이상 알림 대시보드", "speedometer2", page_dashboard),
    ("원인 후보 분석", "diagram-3", page_root_cause),
    ("AI 대응 체크리스트", "check2-square", page_checklist),
    ("유사 사례 검색", "search", page_case_search),
    ("조치 보고서 자동 생성", "file-earmark-text", page_report),
    ("데이터 업로드 / 샘플 데이터", "database", page_data),
]
PAGES = {title: fn for title, _, fn in NAV}


def main():
    with st.sidebar:
        sidebar_brand()
        choice = option_menu(
            menu_title=None,
            options=[title for title, _, _ in NAV],
            icons=[icon for _, icon, _ in NAV],
            default_index=0,
            styles={
                # option_menu는 자체 iframe(흰 배경)에서 렌더링되어 CSS를 투명하게
                # 만들 수 없으므로, container 배경을 사이드바 네이비 색으로 직접 맞춘다.
                "container": {"padding": "0", "background-color": T["sidebar"]},
                "icon": {"font-size": "15px", "color": "rgba(206,217,229,0.85)"},
                "nav-link": {
                    "font-size": "14px", "text-align": "left", "margin": "1px 0",
                    "padding": "8px 12px", "border-radius": "8px",
                    "color": "rgba(206,217,229,0.85)",
                    "--hover-color": "#1b273a",
                },
                "nav-link-selected": {
                    "background-color": T["sidebar_accent"], "color": "#ffffff",
                    "font-weight": "600",
                },
            },
        )
        sidebar_notice()

    try:
        PAGES[choice]()
    except Exception as e:
        st.error(f"화면을 표시하는 중 오류가 발생했습니다: {e}")
        st.info("데이터 형식 문제일 수 있습니다. '데이터 업로드 / 샘플 데이터' 메뉴에서 데이터 상태를 확인해주세요.")


if __name__ == "__main__":
    main()
