# -*- coding: utf-8 -*-
"""
Risk Scoring 모듈
Lot별 위험도 점수(0~100)와 High/Medium/Low 등급, 한 줄 설명을 계산한다.
규칙 기반이지만 판단 근거를 함께 남겨 엔지니어가 "왜 위험한지"를 확인할 수 있게 한다.
"""

import numpy as np
import pandas as pd

from src.data_generator import SPEC


def _out_of_range(value, low, high) -> bool:
    return pd.notna(value) and (value < low or value > high)


def add_risk_scores(df: pd.DataFrame) -> pd.DataFrame:
    """데이터프레임에 risk_score(0~100), risk_level, risk_reason 컬럼을 추가한다."""
    df = df.copy()

    mean_rate = df["defect_rate"].mean()
    std_rate = df["defect_rate"].std() or 0.0
    high_rate_threshold = mean_rate + 2 * std_rate

    # 검사 장비 편차 의심: 장비별 평균 defect_count가 전체 평균의 1.4배 이상이면 편차 의심
    tool_mean = df.groupby("inspection_tool")["defect_count"].mean()
    overall_mean_count = df["defect_count"].mean()
    biased_tools = set(tool_mean[tool_mean > overall_mean_count * 1.4].index)

    scores, levels, reasons = [], [], []
    for _, row in df.iterrows():
        score = 0.0
        why = []

        # 1) defect_rate 정규화 점수 (최대 25점)
        if std_rate > 0:
            z = (row["defect_rate"] - mean_rate) / std_rate
            score += float(np.clip(z, 0, 4)) / 4 * 25
            if row["defect_rate"] >= high_rate_threshold:
                why.append("불량률이 전체 평균+2σ 이상")

        # 2) defect_count 점수 (최대 15점)
        score += float(np.clip(row["defect_count"] / 15, 0, 1)) * 15
        if row["defect_count"] >= 10:
            why.append(f"불량 수량 {int(row['defect_count'])}건")

        # 3) alarm_count 점수 (최대 10점)
        score += float(np.clip(row["alarm_count"] / 4, 0, 1)) * 10
        if row["alarm_count"] >= 3:
            why.append(f"알람 {int(row['alarm_count'])}회 발생")

        # 4) 재작업 여부 (10점)
        if bool(row["rework_required"]):
            score += 10
            why.append("재작업 필요 판정")

        # 5) Filter 사용 시간 초과 (8점)
        if row["filter_usage_hours"] > SPEC["filter_usage_hours_max"]:
            score += 8
            why.append(f"Filter 사용 {row['filter_usage_hours']:.0f}시간(기준 {SPEC['filter_usage_hours_max']:.0f}시간 초과)")

        # 6) Bath 온도 이탈 (7점)
        if _out_of_range(row["bath_temp"], *SPEC["bath_temp"]):
            score += 7
            why.append(f"Bath 온도 {row['bath_temp']:.1f}℃ 기준 이탈")

        # 7) 약액 농도 이탈 (7점)
        if _out_of_range(row["chemical_concentration"], *SPEC["chemical_concentration"]):
            score += 7
            why.append(f"약액 농도 {row['chemical_concentration']:.3f} 기준 이탈")

        # 8) DI Water 비저항 저하 (7점)
        if row["di_water_resistivity"] < SPEC["di_water_resistivity_min"]:
            score += 7
            why.append(f"DI Water 비저항 {row['di_water_resistivity']:.2f} 기준 미달")

        # 9) 건조 조건 이상 (7점)
        if (row["spin_dry_rpm"] < SPEC["spin_dry_rpm"][0]
                or row["drying_time_sec"] < SPEC["drying_time_sec_min"]):
            score += 7
            why.append("Spin Dry 조건(RPM/시간) 기준 미달")

        # 10) 유량 이탈 (4점) + 검사 편차 의심 (4점)
        if _out_of_range(row["flow_rate"], *SPEC["flow_rate"]):
            score += 4
            why.append(f"유량 {row['flow_rate']:.1f} LPM 기준 이탈")
        if row["inspection_tool"] in biased_tools and row["defect_count"] > overall_mean_count:
            score += 4
            why.append(f"{row['inspection_tool']} 검사 편차 의심")

        score = float(np.clip(score, 0, 100))
        scores.append(round(score, 1))
        levels.append("High" if score >= 50 else ("Medium" if score >= 25 else "Low"))
        reasons.append("; ".join(why) if why else "관리 기준 내 정상 범위")

    df["risk_score"] = scores
    df["risk_level"] = levels
    df["risk_reason"] = reasons
    return df


def is_high_risk(df_scored: pd.DataFrame, min_score: float = 50.0) -> pd.Series:
    """High Risk 판정.

    규칙 기반 조건(불량률/알람/재작업/기준 이탈) 중 하나 이상에 해당하면서
    risk_score가 min_score(기본 50점) 이상인 Lot만 High Risk로 선별한다.
    → 단순 기준 이탈 Lot이 모두 잡히지 않도록 '확인 우선순위가 높은 소수'로 좁힌다.
    """
    mean_rate = df_scored["defect_rate"].mean()
    std_rate = df_scored["defect_rate"].std() or 0.0
    cond = (
        (df_scored["defect_rate"] >= mean_rate + 2 * std_rate)
        | (df_scored["defect_count"] >= 10)
        | (df_scored["alarm_count"] >= 3)
        | (df_scored["rework_required"].astype(bool))
        | (df_scored["filter_usage_hours"] > SPEC["filter_usage_hours_max"])
        | (df_scored["bath_temp"] < SPEC["bath_temp"][0]) | (df_scored["bath_temp"] > SPEC["bath_temp"][1])
        | (df_scored["chemical_concentration"] < SPEC["chemical_concentration"][0])
        | (df_scored["chemical_concentration"] > SPEC["chemical_concentration"][1])
        | (df_scored["di_water_resistivity"] < SPEC["di_water_resistivity_min"])
        | (df_scored["flow_rate"] < SPEC["flow_rate"][0]) | (df_scored["flow_rate"] > SPEC["flow_rate"][1])
        | (df_scored["spin_dry_rpm"] < SPEC["spin_dry_rpm"][0])
        | (df_scored["drying_time_sec"] < SPEC["drying_time_sec_min"])
    )
    # risk_score 50점 이상 조건을 함께 적용해 '선별된 소수'만 High Risk로 표시
    return cond & (df_scored["risk_score"] >= min_score)


def lot_summary_sentence(row: pd.Series, df: pd.DataFrame) -> str:
    """High Risk Lot에 대한 한 줄 설명 문장을 생성한다."""
    parts = []
    eq = row["equipment_id"]

    # 동일 설비의 최근 불량 경향
    eq_recent = df[df["equipment_id"] == eq].sort_values("date").tail(15)
    if eq_recent["defect_count"].mean() > df["defect_count"].mean() * 1.3:
        main_defect = row["defect_type"] if row["defect_type"] != "None" else "표면"
        parts.append(f"{eq}에서 {main_defect} 불량이 평균 대비 높게 발생하고 있습니다")

    if row["filter_usage_hours"] > SPEC["filter_usage_hours_max"]:
        parts.append("Filter 사용 시간이 기준치를 초과해 세정 효율 저하 가능성이 있습니다")
    if (row["spin_dry_rpm"] < SPEC["spin_dry_rpm"][0]
            or row["drying_time_sec"] < SPEC["drying_time_sec_min"]):
        parts.append("Spin Dry 조건이 기준보다 낮아 Drying Mark 발생 가능성이 있습니다")
    if row["di_water_resistivity"] < SPEC["di_water_resistivity_min"]:
        parts.append("DI Water 비저항이 기준 미달로 Water Mark/Metal 오염 가능성이 있습니다")
    if _out_of_range(row["bath_temp"], *SPEC["bath_temp"]):
        parts.append("Bath 온도가 관리 범위를 벗어나 표면 얼룩성 불량 가능성이 있습니다")
    if _out_of_range(row["chemical_concentration"], *SPEC["chemical_concentration"]):
        parts.append("약액 농도가 기준을 벗어나 세정력 변동 가능성이 있습니다")

    # 동일 Carrier 반복 패턴
    car = df[df["carrier_id"] == row["carrier_id"]]
    if len(car) >= 3 and car["defect_rate"].mean() > df["defect_rate"].mean() * 1.5:
        parts.append(f"동일 Carrier({row['carrier_id']}) 사용 Lot에서 불량률 상승 패턴이 반복되어 Carrier 오염 가능성을 확인해야 합니다")

    # 검사 장비 편차
    tool_mean = df.groupby("inspection_tool")["defect_count"].mean()
    if (row["inspection_tool"] in tool_mean.index
            and tool_mean[row["inspection_tool"]] > df["defect_count"].mean() * 1.4):
        parts.append(f"{row['inspection_tool']} 검사 장비에서만 불량 집계가 높아 검사 편차 가능성도 함께 확인해야 합니다")

    if not parts:
        parts.append("불량 수량 또는 알람이 평소보다 높아 공정 조건과 검사 결과를 함께 확인해야 합니다")
    return ". ".join(parts) + "."
