# -*- coding: utf-8 -*-
"""
유사 사례 검색 모듈
선택한 Lot의 불량 유형/공정 단계/설비/검사 편차 여부/원인 후보를 기준으로
과거 사례(past_cases.csv)와의 유사도를 규칙 기반 점수로 계산해 상위 사례를 반환한다.

점수 규칙:
- defect_type 일치        +35
- root_cause 후보 일치     +30
- process_stage 일치       +15
- equipment_id 일치        +10
- 검사 편차 이슈 일치       +10
"""

import re

import pandas as pd


def register_case(cases_path: str, row: pd.Series, top_candidate: dict | None,
                  actions: str, result: str, lesson_learned: str) -> str:
    """확정된 조치 내용을 과거 사례 DB(past_cases.csv)에 등록한다. (피드백 루프)

    보고서를 확정한 시점의 Lot 정보 + 1순위 원인 후보 + 엔지니어가 입력한
    조치/결과/교훈을 새 사례로 저장해, 이후 유사 사례 검색에서 바로 활용된다.
    새로 부여된 case_id를 반환한다.
    """
    cases = pd.read_csv(cases_path)

    # 기존 case_id의 최대 번호 + 1로 새 ID 부여 (CASE-011, CASE-012, ...)
    nums = [int(m.group(1)) for cid in cases["case_id"].astype(str)
            if (m := re.search(r"(\d+)$", cid))]
    new_id = f"CASE-{(max(nums) + 1 if nums else 1):03d}"

    root_cause = top_candidate["원인 후보"] if top_candidate else "Unknown"
    defect = row["defect_type"] if row["defect_type"] != "None" else "표면 품질"
    symptoms = (f"{row['date']} {row['equipment_id']}에서 처리된 {row['lot_id']}에서 "
                f"{defect} 불량 {int(row['defect_count'])}건 발생"
                f" (불량률 {row['defect_rate']*100:.2f}%, 알람 {int(row['alarm_count'])}회)")

    new_case = pd.DataFrame([{
        "case_id": new_id,
        "case_title": f"{defect} 이상 대응 - {row['lot_id']} ({root_cause})",
        "defect_type": row["defect_type"],
        "process_stage": row["process_stage"],
        "equipment_id": row["equipment_id"],
        "root_cause": root_cause,
        "symptoms": symptoms,
        "actions": actions.strip(),
        "result": result.strip(),
        "lesson_learned": lesson_learned.strip(),
    }])
    pd.concat([cases, new_case], ignore_index=True).to_csv(
        cases_path, index=False, encoding="utf-8-sig")
    return new_id


def search_similar_cases(cases_df: pd.DataFrame, row: pd.Series,
                         candidates: list[dict], top_k: int = 3) -> list[dict]:
    """유사도 상위 top_k개의 과거 사례를 반환한다."""
    cause_names = {c["원인 후보"] for c in candidates}
    tool_issue = "Inspection tool variation" in cause_names

    results = []
    for _, case in cases_df.iterrows():
        score = 0
        matched = []

        if case["defect_type"] == row["defect_type"]:
            score += 35
            matched.append(f"불량 유형 일치({case['defect_type']})")
        if case["root_cause"] in cause_names:
            score += 30
            matched.append(f"원인 후보 일치({case['root_cause']})")
        if case["process_stage"] == row["process_stage"]:
            score += 15
            matched.append(f"공정 단계 일치({case['process_stage']})")
        if case["equipment_id"] == row["equipment_id"]:
            score += 10
            matched.append(f"설비 일치({case['equipment_id']})")
        if tool_issue and case["root_cause"] == "Inspection tool variation":
            score += 10
            matched.append("검사 편차 이슈 일치")

        results.append({
            "유사도": score,
            "매칭 근거": ", ".join(matched) if matched else "직접 일치 항목 없음",
            "case": case,
            "시사점": _implication(case, row, cause_names),
        })

    results.sort(key=lambda r: r["유사도"], reverse=True)
    return results[:top_k]


def _implication(case: pd.Series, row: pd.Series, cause_names: set) -> str:
    """과거 사례를 현재 Lot에 적용할 때의 시사점 문장을 생성한다."""
    base = case["lesson_learned"]
    if case["root_cause"] in cause_names:
        return (f"현재 Lot에도 동일한 원인 후보({case['root_cause']})가 제시되어 있습니다. "
                f"과거 조치({case['actions'].split(',')[0].strip()})를 우선 검토할 가치가 있습니다. "
                f"교훈: {base}")
    if case["defect_type"] == row["defect_type"]:
        return (f"불량 유형({case['defect_type']})이 동일하므로 과거 사례의 확인 순서를 참고할 수 있습니다. "
                f"교훈: {base}")
    return f"직접 일치도는 낮지만 대응 절차 참고용으로 활용할 수 있습니다. 교훈: {base}"
