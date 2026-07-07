# -*- coding: utf-8 -*-
"""
조치 보고서 자동 생성 모듈
선택한 Lot, 원인 후보, 체크리스트, 유사 사례를 바탕으로 Markdown 보고서를 생성한다.
템플릿 기반 생성이며, 추후 generate_report_with_llm()에 LLM API를 연결해
자연어 요약 품질을 높일 수 있도록 함수를 분리해 두었다.
"""

from datetime import datetime

import pandas as pd

from src.data_generator import SPEC


def _spec_violations(row: pd.Series) -> list[str]:
    """관리 기준 이탈 항목 목록을 문장으로 반환한다."""
    v = []
    if not (SPEC["bath_temp"][0] <= row["bath_temp"] <= SPEC["bath_temp"][1]):
        v.append(f"Bath 온도 {row['bath_temp']:.1f}℃ (기준 {SPEC['bath_temp'][0]:.0f}~{SPEC['bath_temp'][1]:.0f}℃)")
    if not (SPEC["chemical_concentration"][0] <= row["chemical_concentration"] <= SPEC["chemical_concentration"][1]):
        v.append(f"약액 농도 {row['chemical_concentration']:.3f} (기준 {SPEC['chemical_concentration'][0]}~{SPEC['chemical_concentration'][1]})")
    if row["di_water_resistivity"] < SPEC["di_water_resistivity_min"]:
        v.append(f"DI Water 비저항 {row['di_water_resistivity']:.2f} MΩ·cm (기준 {SPEC['di_water_resistivity_min']} 이상)")
    if row["filter_usage_hours"] > SPEC["filter_usage_hours_max"]:
        v.append(f"Filter 사용 시간 {row['filter_usage_hours']:.0f}시간 (기준 {SPEC['filter_usage_hours_max']:.0f}시간 이하)")
    if not (SPEC["flow_rate"][0] <= row["flow_rate"] <= SPEC["flow_rate"][1]):
        v.append(f"유량 {row['flow_rate']:.1f} LPM (기준 {SPEC['flow_rate'][0]:.0f}~{SPEC['flow_rate'][1]:.0f} LPM)")
    if row["spin_dry_rpm"] < SPEC["spin_dry_rpm"][0]:
        v.append(f"Spin Dry RPM {row['spin_dry_rpm']:.0f} (기준 {SPEC['spin_dry_rpm'][0]:.0f} 이상)")
    if row["drying_time_sec"] < SPEC["drying_time_sec_min"]:
        v.append(f"건조 시간 {row['drying_time_sec']:.0f}초 (기준 {SPEC['drying_time_sec_min']:.0f}초 이상)")
    return v


def generate_report(df: pd.DataFrame, row: pd.Series, candidates: list[dict],
                    checklist: list[tuple[str, list[str]]],
                    similar_cases: list[dict]) -> str:
    """Markdown 형식의 공정 이상 대응 보고서를 생성한다."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    violations = _spec_violations(row)
    mean_rate = df["defect_rate"].mean()
    rate_ratio = row["defect_rate"] / mean_rate if mean_rate > 0 else 0

    same_eq = df[df["equipment_id"] == row["equipment_id"]]
    same_carrier = df[df["carrier_id"] == row["carrier_id"]]

    # --- 1~2. 현상 및 판단 근거 -------------------------------------------------
    lines = [
        "# 공정 이상 대응 보고서",
        "",
        f"- 작성 일시: {now} (AI Process Copilot 자동 생성)",
        f"- 본 보고서는 데이터 기반 분석 결과이며, 최종 판단은 담당 엔지니어가 수행합니다.",
        "",
        "## 1. 현상 요약",
        "",
        f"- 발생 Lot: **{row['lot_id']}** ({row['date']})",
        f"- 공정 단계: {row['process_stage']}",
        f"- 설비: {row['equipment_id']}",
        f"- 검사 장비: {row['inspection_tool']}",
        f"- 불량 유형: {row['defect_type']}",
        f"- 불량 수량: {int(row['defect_count'])}건",
        f"- 불량률: {row['defect_rate']*100:.2f}% (전체 평균 {mean_rate*100:.2f}%)",
        f"- 재작업 필요 여부: {'예' if row['rework_required'] else '아니오'}",
        "",
        "## 2. 이상 판단 근거",
        "",
        f"- 불량률이 전체 평균 대비 약 **{rate_ratio:.1f}배** 수준입니다.",
        f"- 동일 설비({row['equipment_id']}) 처리 Lot의 평균 불량 수량: {same_eq['defect_count'].mean():.1f}건",
        f"- 동일 Carrier({row['carrier_id']}) 사용 Lot의 평균 불량률: {same_carrier['defect_rate'].mean()*100:.2f}%",
        f"- 알람 발생: {int(row['alarm_count'])}회",
    ]
    if violations:
        lines.append("- 관리 기준 이탈 항목:")
        lines += [f"  - {v}" for v in violations]
    else:
        lines.append("- 관리 기준 이탈 항목: 없음 (주요 공정 조건은 관리 범위 내)")

    tool_mean = df.groupby("inspection_tool")["defect_count"].mean()
    if row["inspection_tool"] in tool_mean.index and tool_mean[row["inspection_tool"]] > df["defect_count"].mean() * 1.4:
        lines.append(f"- 검사 장비 {row['inspection_tool']}의 집계가 타 장비 대비 높아 **검사 편차 가능성**도 함께 확인이 필요합니다.")

    # --- 3. 추정 원인 후보 -------------------------------------------------------
    lines += ["", "## 3. 추정 원인 후보", ""]
    for i, c in enumerate(candidates[:3], 1):
        lines += [
            f"### {i}순위: {c['원인 후보']}",
            "",
            f"- 가능성 점수: {c['가능성 점수']}점",
            f"- 근거: {c['판단 근거']}",
            f"- 확인 필요 데이터: {c['확인해야 할 데이터']}",
            f"- 우선 확인 액션: {c['우선 확인 액션']}",
            "",
        ]

    # --- 4. 체크리스트 요약 ------------------------------------------------------
    lines += ["## 4. 우선 확인 체크리스트", ""]
    for section, items in checklist:
        lines.append(f"**{section}**")
        lines += [f"- [ ] {item}" for item in items]
        lines.append("")

    # --- 5. 유사 사례 ------------------------------------------------------------
    lines += ["## 5. 유사 과거 사례", ""]
    if similar_cases:
        for sc in similar_cases:
            case = sc["case"]
            lines += [
                f"### {case['case_title']} (유사도 {sc['유사도']}점)",
                "",
                f"- 원인: {case['root_cause']}",
                f"- 조치: {case['actions']}",
                f"- 결과: {case['result']}",
                f"- 현재 이슈에 적용할 점: {sc['시사점']}",
                "",
            ]
    else:
        lines.append("- 유사 사례 없음")

    # --- 6~7. 조치 제안 ----------------------------------------------------------
    top_cause = candidates[0]["원인 후보"] if candidates else "Unknown"
    lines += [
        "## 6. 임시 조치 제안",
        "",
        f"- Hold 여부: {'권장 (불량 수량/재작업 판정 기준 초과)' if row['rework_required'] or row['defect_count'] >= 10 else '데이터 확인 후 판단'}",
        f"- 재작업 여부: {'재작업 필요 판정됨' if row['rework_required'] else '현재 기준 미해당, 검사 결과 재확인 권장'}",
        f"- 처분 제안: **{row.get('disposition', '-')}** — {row.get('disposition_reason', '')}",
        "- 추가 샘플 확인: 동일 조건 처리 Lot 중 2~3개 Lot 추가 검사 권장",
        f"- 추적 대상: 동일 설비({row['equipment_id']}) 및 동일 Carrier({row['carrier_id']}) 사용 Lot",
        "- 공정 조건 확인: Filter, DI Water, Chemical, Spin Dry 조건 순으로 기준 대비 확인",
        f"- 검사 장비 편차 확인: {row['inspection_tool']} Calibration 상태 및 교차 검증",
        "",
        "## 7. 재발 방지 제안",
        "",
        f"- 관리 기준 보완: 이번 이상의 핵심 항목({top_cause})을 일상 모니터링 지표에 추가",
        "- 작업자 공유: 교대 근무자에게 이상 내용과 확인 포인트 공유",
        "- 모니터링 항목 추가: 이탈 발생 조건에 대한 사전 알람 기준 검토",
        "- 설비/자재 점검 주기 조정: Filter·Carrier·약액 교체/세정 주기 재검토",
        "- 세정 조건 및 건조 Recipe 기준 재확인",
        "- 검사 장비 점검 주기 및 Calibration 기준 확인",
        "",
        "## 8. 최종 요약",
        "",
        _final_summary(row, candidates, rate_ratio),
    ]
    return "\n".join(lines)


def _final_summary(row: pd.Series, candidates: list[dict], rate_ratio: float) -> str:
    """신입 엔지니어도 이해할 수 있는 쉬운 문장의 최종 요약."""
    top = candidates[0] if candidates else None
    defect = row["defect_type"] if row["defect_type"] != "None" else "표면 품질"
    s = (f"{row['date']}에 {row['equipment_id']} 설비에서 처리된 {row['lot_id']} Lot에서 "
         f"{defect} 불량이 {int(row['defect_count'])}건 발생했습니다. "
         f"이는 평소보다 약 {rate_ratio:.1f}배 높은 수준입니다. ")
    if top:
        s += (f"데이터를 보면 가장 가능성이 높은 원인은 **{top['원인 후보']}**(가능성 {top['가능성 점수']}점)입니다. "
              f"먼저 \"{top['우선 확인 액션']}\" 이 액션부터 진행하세요. ")
    s += ("체크리스트를 위에서부터 순서대로 확인하면 숙련자와 같은 순서로 원인을 좁혀갈 수 있습니다. "
          "이 보고서는 AI가 확인해야 할 근거와 다음 액션을 정리한 것이며, 최종 판단과 조치 결정은 담당 엔지니어가 수행합니다.")
    return s


def generate_report_with_llm(*args, api_key: str | None = None, **kwargs) -> str:
    """
    (확장 포인트) LLM API 연동용 자리.
    api_key 제공 시 generate_report() 결과를 초안으로 LLM에 전달해 자연어 품질을
    높이는 방식으로 확장할 수 있다. 현재는 템플릿 기반 결과를 그대로 반환한다.
    """
    # TODO: OpenAI/Gemini/Claude API 연동 시 이 함수만 수정하면 된다.
    return generate_report(*args, **kwargs)
