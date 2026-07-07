# -*- coding: utf-8 -*-
"""
원인 후보 분석 모듈
선택한 Lot의 공정 조건과 주변 Lot(동일 설비/Carrier/검사장비)의 패턴을 규칙 기반으로
분석해 원인 후보 목록을 생성한다.

각 후보는 {원인명, 가능성 점수, 판단 근거, 확인할 데이터, 우선 확인 액션} 형태로 반환한다.
추후 LLM API를 연결할 경우 analyze_lot()의 결과를 프롬프트 컨텍스트로 넘기는 구조로 확장한다.
"""

import pandas as pd

from src.data_generator import SPEC


def _candidate(name, score, evidence, data_to_check, action):
    return {
        "원인 후보": name,
        "가능성 점수": int(min(max(score, 5), 98)),
        "판단 근거": evidence,
        "확인해야 할 데이터": data_to_check,
        "우선 확인 액션": action,
    }


def analyze_lot(df: pd.DataFrame, lot_id: str) -> list[dict]:
    """특정 Lot의 원인 후보 리스트를 가능성 점수 내림차순으로 반환한다."""
    row = df[df["lot_id"] == lot_id].iloc[0]
    candidates = []

    # ------------------------------------------------------------------ Carrier
    same_carrier = df[df["carrier_id"] == row["carrier_id"]]
    overall_rate = df["defect_rate"].mean()
    if len(same_carrier) >= 3 and same_carrier["defect_rate"].mean() > overall_rate * 1.5:
        ratio = same_carrier["defect_rate"].mean() / max(overall_rate, 1e-9)
        candidates.append(_candidate(
            "Carrier contamination",
            60 + min(ratio * 8, 30),
            f"동일 Carrier({row['carrier_id']})를 사용한 Lot {len(same_carrier)}건의 평균 불량률이 "
            f"전체 평균 대비 약 {ratio:.1f}배 높습니다. 특정 Carrier에서만 불량이 반복되는 패턴은 "
            f"Carrier 오염 가능성을 시사합니다.",
            "Carrier 세정 이력, 동일 Carrier 사용 Lot의 불량 유형 분포, Carrier 보관 환경",
            f"Carrier {row['carrier_id']}를 사용 중지하고 정밀 세정 후, 해당 Carrier 사용 Lot의 "
            f"표면 검사 결과를 비교하세요.",
        ))

    # ------------------------------------------------------------------- Filter
    if row["filter_usage_hours"] > SPEC["filter_usage_hours_max"]:
        over = row["filter_usage_hours"] - SPEC["filter_usage_hours_max"]
        candidates.append(_candidate(
            "Filter overuse",
            70 + min(over / 3, 25),
            f"해당 Lot의 filter_usage_hours가 {row['filter_usage_hours']:.0f}시간으로 기준치인 "
            f"{SPEC['filter_usage_hours_max']:.0f}시간을 초과했습니다. Filter 노후화는 Particle 및 "
            f"Chemical Residue 불량 증가로 이어질 수 있습니다.",
            "Filter 교체 이력, 유량 변화 추이, 세정 후 검사 결과, 동일 설비 Lot의 불량 추이",
            "Filter 교체 필요 여부를 확인하고, 동일 설비에서 처리된 최근 Lot의 표면 검사 결과를 비교하세요.",
        ))

    # ---------------------------------------------------------------- Bath 온도
    lo, hi = SPEC["bath_temp"]
    if row["bath_temp"] < lo or row["bath_temp"] > hi:
        dev = max(lo - row["bath_temp"], row["bath_temp"] - hi)
        candidates.append(_candidate(
            "Bath temperature drift",
            65 + min(dev * 8, 25),
            f"Bath 온도가 {row['bath_temp']:.1f}℃로 관리 범위({lo:.0f}~{hi:.0f}℃)를 벗어났습니다. "
            f"온도 이탈은 세정 반응 속도에 영향을 주어 Water Mark, Surface Stain을 유발할 수 있습니다.",
            "Bath 온도 트렌드, 온도 센서 교정 이력, 동일 시간대 처리 Lot의 불량 유형",
            "온도 센서 상태를 점검하고 Recipe 기준 온도와 실측값을 비교하세요.",
        ))

    # ------------------------------------------------------------------ 약액 농도
    lo, hi = SPEC["chemical_concentration"]
    if row["chemical_concentration"] < lo or row["chemical_concentration"] > hi:
        dev = max(lo - row["chemical_concentration"], row["chemical_concentration"] - hi)
        direction = "낮아 세정력 부족(Organic Residue)" if row["chemical_concentration"] < lo \
            else "높아 표면 손상/금속 오염(Metal Contamination)"
        candidates.append(_candidate(
            "Chemical concentration deviation",
            65 + min(dev * 250, 25),
            f"약액 농도가 {row['chemical_concentration']:.3f}으로 기준({lo}~{hi})을 벗어났습니다. "
            f"농도가 기준보다 {direction} 가능성이 있습니다.",
            "약액 농도 측정 이력, 약액 교체/보충 이력, 자동 보충 시스템 로그",
            "약액 농도를 재측정하고 필요 시 약액을 교체하세요. 동일 Bath에서 처리된 Lot을 함께 확인하세요.",
        ))

    # ------------------------------------------------------------------ DI Water
    if row["di_water_resistivity"] < SPEC["di_water_resistivity_min"]:
        dev = SPEC["di_water_resistivity_min"] - row["di_water_resistivity"]
        related = df[(df["defect_type"].isin(["Water Mark", "Metal Contamination"]))
                     & (df["date"] == row["date"])]
        extra = f" 같은 날 Water Mark/Metal Contamination 유형 불량이 {len(related)}건 발생했습니다." if len(related) > 1 else ""
        candidates.append(_candidate(
            "DI water quality issue",
            65 + min(dev * 15, 25),
            f"DI Water 비저항이 {row['di_water_resistivity']:.2f} MΩ·cm로 기준"
            f"({SPEC['di_water_resistivity_min']} 이상)보다 낮습니다. DI Water 품질 저하는 "
            f"Water Mark, Metal Contamination을 유발할 수 있습니다.{extra}",
            "DI Water 공급 계통, resistivity trend, rinse 후 검사 결과, 동일 시간대 처리 Lot",
            "DI Water 품질 데이터를 확인하고, 동일 시간대 처리 Lot의 표면 검사 결과를 비교하세요.",
        ))

    # -------------------------------------------------------------------- 유량
    lo, hi = SPEC["flow_rate"]
    if row["flow_rate"] < lo or row["flow_rate"] > hi:
        dev = max(lo - row["flow_rate"], row["flow_rate"] - hi)
        candidates.append(_candidate(
            "Flow rate instability",
            60 + min(dev * 4, 25),
            f"유량이 {row['flow_rate']:.1f} LPM으로 기준({lo:.0f}~{hi:.0f} LPM)을 벗어났습니다. "
            f"유량 불안정은 린스 부족으로 이어져 Chemical Residue를 유발할 수 있습니다.",
            "Flow rate 트렌드, Nozzle 상태, 배관 압력, 동일 설비 최근 Lot의 잔류물성 불량",
            "Flow rate 센서와 Nozzle 상태를 점검하고, 유량 변동 구간에 처리된 Lot을 확인하세요.",
        ))

    # ------------------------------------------------------------------ 건조 조건
    if (row["spin_dry_rpm"] < SPEC["spin_dry_rpm"][0]
            or row["drying_time_sec"] < SPEC["drying_time_sec_min"]):
        issues = []
        if row["spin_dry_rpm"] < SPEC["spin_dry_rpm"][0]:
            issues.append(f"spin_dry_rpm {row['spin_dry_rpm']:.0f}(기준 {SPEC['spin_dry_rpm'][0]:.0f} 이상)")
        if row["drying_time_sec"] < SPEC["drying_time_sec_min"]:
            issues.append(f"drying_time_sec {row['drying_time_sec']:.0f}초(기준 {SPEC['drying_time_sec_min']:.0f}초 이상)")
        candidates.append(_candidate(
            "Drying condition issue",
            62 + 8 * len(issues),
            f"{', '.join(issues)} 조건이 기준에 미달합니다. 건조 부족은 Drying Mark와 "
            f"Water Mark 발생 가능성을 높입니다.",
            "Spin Dry Recipe, 건조 시간, 장비 알람, DI Water Rinse 후 잔류 수분 여부",
            "건조 조건을 기준 Recipe와 비교하고, 동일 조건으로 처리된 Lot의 Drying Mark 발생 여부를 확인하세요.",
        ))

    # ------------------------------------------------------------------ 설비 상태
    eq_df = df[df["equipment_id"] == row["equipment_id"]].sort_values("date")
    if len(eq_df) >= 6:
        recent = eq_df.tail(len(eq_df) // 3 or 1)["defect_count"].mean()
        past = eq_df.head(len(eq_df) - len(eq_df) // 3)["defect_count"].mean()
        if past > 0 and recent > past * 1.5 and recent > df["defect_count"].mean():
            candidates.append(_candidate(
                "Equipment condition issue",
                55 + min((recent / max(past, 0.5)) * 8, 30),
                f"설비 {row['equipment_id']}의 최근 Lot 평균 불량 수량({recent:.1f}건)이 이전 기간"
                f"({past:.1f}건) 대비 크게 증가하는 추세입니다. 설비 상태 저하 가능성이 있습니다.",
                "설비 알람 이력, PM(예방 정비) 이력, 동일 설비 처리 Lot의 시계열 불량 추이",
                f"설비 {row['equipment_id']}의 최근 알람과 PM 이력을 확인하고, 필요 시 점검을 요청하세요.",
            ))

    # ------------------------------------------------------------- 검사 장비 편차
    tool_mean = df.groupby("inspection_tool")["defect_count"].mean()
    overall_count = df["defect_count"].mean()
    tool = row["inspection_tool"]
    if tool in tool_mean.index and tool_mean[tool] > overall_count * 1.4:
        ratio = tool_mean[tool] / max(overall_count, 1e-9)
        candidates.append(_candidate(
            "Inspection tool variation",
            50 + min(ratio * 10, 30),
            f"검사 장비 {tool}의 평균 불량 집계({tool_mean[tool]:.1f}건)가 전체 평균"
            f"({overall_count:.1f}건) 대비 약 {ratio:.1f}배 높습니다. 실제 공정 이상이 아닌 "
            f"검사 편차(과검) 가능성도 함께 확인해야 합니다.",
            "검사 장비 Calibration 이력, 동일 Lot의 타 장비 교차 검사 결과, 장비별 집계 분포",
            f"{tool}의 Calibration 상태를 확인하고, 가능하면 동일 Lot을 다른 검사 장비로 교차 검증하세요.",
        ))

    # 후보가 하나도 없으면 Unknown 안내
    if not candidates:
        candidates.append(_candidate(
            "Unknown (기준 이탈 미검출)",
            30,
            "해당 Lot의 주요 공정 조건은 모두 관리 범위 내에 있습니다. 다만 불량이 발생했다면 "
            "데이터에 기록되지 않은 요인(자재 Lot, 환경, 반송 과정 등)일 수 있습니다.",
            "자재 입고 Lot 정보, 클린룸 환경 데이터, 반송/보관 이력, 작업자 메모",
            "동일 시간대·동일 자재를 사용한 Lot을 추적하고, 현장 작업 메모를 확인하세요.",
        ))

    return sorted(candidates, key=lambda c: c["가능성 점수"], reverse=True)


def analyze_lot_with_llm(df: pd.DataFrame, lot_id: str, api_key: str | None = None) -> list[dict]:
    """
    (확장 포인트) LLM API 연동용 자리.
    api_key가 주어지면 규칙 기반 분석 결과를 프롬프트로 구성해 LLM에 보내는 방식으로
    확장할 수 있다. 현재는 규칙 기반 결과를 그대로 반환한다.
    """
    # TODO: OpenAI/Gemini/Claude API 연동 시 이 함수만 수정하면 된다.
    return analyze_lot(df, lot_id)
