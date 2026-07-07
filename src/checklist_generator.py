# -*- coding: utf-8 -*-
"""
AI 대응 체크리스트 생성 모듈
선택한 Lot의 실제 데이터 값과 원인 후보를 반영해 단계별 확인 체크리스트를 생성한다.
반환 형식: [(섹션명, [체크 항목 문장, ...]), ...]
"""

import pandas as pd

from src.data_generator import SPEC


def generate_checklist(row: pd.Series, candidates: list[dict]) -> list[tuple[str, list[str]]]:
    """Lot 데이터(row)와 원인 후보 리스트를 바탕으로 체크리스트를 생성한다."""
    cause_names = [c["원인 후보"] for c in candidates]
    defect = row["defect_type"] if row["defect_type"] != "None" else "(불량 유형 없음)"

    sections: list[tuple[str, list[str]]] = []

    sections.append(("1. 현상 확인", [
        f"해당 Lot({row['lot_id']})의 defect_type({defect})과 defect_count({int(row['defect_count'])}건)를 확인한다.",
        f"불량률({row['defect_rate']*100:.2f}%)이 평소 수준 대비 얼마나 높은지 확인한다.",
        f"알람 발생 이력({int(row['alarm_count'])}회)의 상세 내용을 확인한다.",
    ]))

    sections.append(("2. 데이터 확인", [
        f"동일 설비({row['equipment_id']})에서 최근 3일간 동일 불량이 반복되었는지 확인한다.",
        f"동일 carrier_id({row['carrier_id']})를 사용한 Lot에서 defect_rate가 상승했는지 확인한다.",
        "동일 제품/공정 조건 Lot의 불량 추이를 비교한다.",
    ]))

    sections.append(("3. 설비 조건 확인", [
        f"설비 {row['equipment_id']}의 최근 알람 및 PM(예방 정비) 이력을 확인한다.",
        f"filter_usage_hours({row['filter_usage_hours']:.0f}시간)가 기준치({SPEC['filter_usage_hours_max']:.0f}시간)를 초과했는지 확인한다.",
    ]))

    sections.append(("4. 세정 조건 확인", [
        f"bath_temp({row['bath_temp']:.1f}℃)가 관리 범위({SPEC['bath_temp'][0]:.0f}~{SPEC['bath_temp'][1]:.0f}℃) 내에 있었는지 확인한다.",
        f"chemical_concentration({row['chemical_concentration']:.3f})이 관리 범위({SPEC['chemical_concentration'][0]}~{SPEC['chemical_concentration'][1]}) 내에 있었는지 확인한다.",
        f"flow_rate({row['flow_rate']:.1f} LPM)가 기준 범위({SPEC['flow_rate'][0]:.0f}~{SPEC['flow_rate'][1]:.0f} LPM)에서 벗어났는지 확인한다.",
    ]))

    sections.append(("5. Carrier 이력 확인", [
        f"Carrier {row['carrier_id']}의 세정 이력과 마지막 세정 시점을 확인한다.",
        "동일 Carrier 사용 Lot의 불량 유형이 유사한 패턴인지 확인한다.",
    ]))

    sections.append(("6. DI Water 및 Chemical 상태 확인", [
        f"di_water_resistivity({row['di_water_resistivity']:.2f} MΩ·cm)가 기준({SPEC['di_water_resistivity_min']} 이상) 이하로 저하되었는지 확인한다.",
        "약액 교체/보충 이력과 약액 수명을 확인한다.",
    ]))

    sections.append(("7. 건조 조건 확인", [
        f"spin_dry_rpm({row['spin_dry_rpm']:.0f})과 drying_time_sec({row['drying_time_sec']:.0f}초)이 기준 Recipe와 일치하는지 확인한다.",
        "DI Water Rinse 후 건조 전 대기 시간이 길지 않았는지 확인한다.",
    ]))

    sections.append(("8. 검사 장비 편차 확인", [
        f"검사 장비 {row['inspection_tool']}에서만 불량이 높게 집계되는지 장비별 분포를 확인한다.",
        "필요 시 동일 Lot을 다른 검사 장비로 교차 검증한다.",
    ]))

    # 임시 조치: 원인 후보에 따라 항목 보강
    temp = [
        "재작업 필요 여부를 판단하고 임시 Hold 여부를 기록한다.",
        "동일 조건(설비/Carrier/시간대)으로 처리된 Lot의 추가 샘플 검사를 진행한다.",
    ]
    if "Filter overuse" in cause_names:
        temp.append("Filter 교체를 요청하고 교체 전 처리 Lot을 추적 리스트에 올린다.")
    if "Carrier contamination" in cause_names:
        temp.append(f"Carrier {row['carrier_id']}를 사용 중지하고 정밀 세정을 의뢰한다.")
    if "DI water quality issue" in cause_names:
        temp.append("DI Water 공급 계통 점검을 요청하고 비저항 회복 여부를 확인한다.")
    if "Drying condition issue" in cause_names:
        temp.append("Spin Dry Recipe를 기준값으로 복원하고 확인 Lot을 처리한다.")
    disposition = row.get("disposition")
    if disposition == "등급 하향 판매 검토":
        temp.append("재작업 대신 등급 하향 판매(하위 스펙 고객사向)로 구제 가능한지 품질/영업 부서와 협의한다.")
    elif disposition == "Scrap 검토":
        temp.append("불량 수량이 많아 재작업 대신 폐기(Scrap) 처리 여부를 검토한다.")
    sections.append(("9. 임시 조치", temp))

    sections.append(("10. 재발 방지 조치", [
        "이번 이상의 원인 항목을 관리 기준(모니터링 항목)에 추가할지 검토한다.",
        "설비/자재(Filter, Carrier, 약액) 점검·교체 주기를 조정할지 검토한다.",
        "동일 유형 이상 발생 시 참고할 수 있도록 사례 DB에 등록한다.",
    ]))

    sections.append(("11. 보고 및 공유", [
        "확인 결과를 바탕으로 조치 보고서를 생성한다.",
        "교대 근무자 및 관련 부서(품질/설비)에 이상 내용과 조치 상태를 공유한다.",
    ]))

    return sections
