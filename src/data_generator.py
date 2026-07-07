# -*- coding: utf-8 -*-
"""
가상 공정 데이터 생성기
반도체 Final Cleaning & Surface Inspection 공정을 가정한 샘플 데이터를 생성한다.
- data/sample_process_data.csv : Lot 단위 공정/검사 데이터 (300행 이상)
- data/past_cases.csv          : 과거 이상 대응 사례 데이터

특정 기간/조건에 의도적으로 이상 패턴을 심어 데모에서 이상 탐지 흐름이 보이도록 한다.
"""

import os
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# 공정 관리 기준 (SPEC). 앱 전체에서 공유하는 기준 범위.
# ---------------------------------------------------------------------------
SPEC = {
    "bath_temp": (23.0, 27.0),              # ℃
    "chemical_concentration": (0.95, 1.05), # 상대 농도
    "di_water_resistivity_min": 17.5,       # MΩ·cm 이상
    "filter_usage_hours_max": 120.0,        # 시간 이하
    "flow_rate": (45.0, 55.0),              # LPM
    "spin_dry_rpm": (2800.0, 3200.0),       # rpm
    "drying_time_sec_min": 55.0,            # 초 이상
}

PROCESS_STAGES = [
    "Pre-Rinse",
    "Chemical Cleaning",
    "DI Water Rinse",
    "Spin Dry",
    "Final Surface Inspection",
]
EQUIPMENTS = ["FC-CLN-A01", "FC-CLN-A02", "FC-CLN-B01", "FC-CLN-B02"]
INSPECTION_TOOLS = ["INS-A01", "INS-A02", "INS-B01"]
PRODUCT_TYPES = ["PKG-A", "PKG-B", "PKG-C"]
CARRIERS = [f"CAR-{i:02d}" for i in range(1, 11)]

DEFECT_TYPES = [
    "Particle", "Water Mark", "Metal Contamination", "Organic Residue",
    "Chemical Residue", "Drying Mark", "Surface Stain", "None",
]

LOT_SIZE = 500  # Lot당 유닛 수 (defect_rate = defect_count / LOT_SIZE)


def _normal_params(rng):
    """관리 범위 내의 정상 공정 조건을 생성한다."""
    return {
        "rinse_time_sec": round(float(rng.normal(300, 8)), 1),
        "bath_temp": round(float(rng.normal(25.0, 0.6)), 2),
        "chemical_concentration": round(float(rng.normal(1.0, 0.015)), 3),
        "di_water_resistivity": round(float(rng.normal(18.1, 0.15)), 2),
        "filter_usage_hours": round(float(rng.uniform(10, 110)), 1),
        "flow_rate": round(float(rng.normal(50.0, 1.5)), 1),
        "spin_dry_rpm": round(float(rng.normal(3000, 60)), 0),
        "drying_time_sec": round(float(rng.normal(65, 3)), 1),
    }


# 이상 시나리오 정의: (root_cause_label, 파라미터 변형 함수, 유발 불량 유형 후보)
def _scenarios(rng):
    return [
        ("Filter overuse",
         {"filter_usage_hours": round(float(rng.uniform(121, 165)), 1)},
         ["Particle", "Chemical Residue"]),
        ("Bath temperature drift",
         {"bath_temp": round(float(rng.choice([rng.uniform(20.5, 22.7), rng.uniform(27.3, 29.5)])), 2)},
         ["Water Mark", "Surface Stain"]),
        ("Chemical concentration deviation",
         {"chemical_concentration": round(float(rng.choice([rng.uniform(0.85, 0.94), rng.uniform(1.06, 1.15)])), 3)},
         ["Organic Residue", "Metal Contamination"]),
        ("DI water quality issue",
         {"di_water_resistivity": round(float(rng.uniform(16.2, 17.4)), 2)},
         ["Metal Contamination", "Water Mark"]),
        ("Flow rate instability",
         {"flow_rate": round(float(rng.choice([rng.uniform(38, 44.5), rng.uniform(55.5, 62)])), 1)},
         ["Chemical Residue"]),
        ("Drying condition issue",
         {"spin_dry_rpm": round(float(rng.uniform(2450, 2790)), 0),
          "drying_time_sec": round(float(rng.uniform(40, 54)), 1)},
         ["Drying Mark"]),
        ("Carrier contamination", {}, ["Surface Stain", "Particle"]),
        ("Equipment condition issue", {}, ["Particle", "Chemical Residue"]),
        ("Inspection tool variation", {}, ["Particle", "Water Mark"]),
        ("Unknown", {}, ["Particle", "Water Mark", "Surface Stain"]),
    ]


MEMO_TEMPLATES = {
    "Normal": "특이사항 없음. 표면 검사 정상 통과.",
    "Filter overuse": "Filter 사용 시간 초과 상태에서 진행됨. Particle성 이물 관찰.",
    "Bath temperature drift": "Bath 온도 기준 이탈 알람 발생. 표면 얼룩성 불량 관찰.",
    "Chemical concentration deviation": "약액 농도 측정값 기준 이탈. 잔류물성 불량 관찰.",
    "DI water quality issue": "DI Water 비저항 저하 경향 확인. 린스 후 얼룩 관찰.",
    "Flow rate instability": "유량 변동 알람 발생. 약액 잔류 의심.",
    "Drying condition issue": "건조 조건 기준 미달. Drying Mark 관찰.",
    "Carrier contamination": "동일 Carrier 사용 Lot에서 유사 불량 반복. Carrier 오염 의심.",
    "Equipment condition issue": "동일 설비에서 불량 반복 발생. 설비 상태 점검 필요.",
    "Inspection tool variation": "특정 검사 장비에서만 불량 집계 높음. 검사 편차 의심.",
    "Unknown": "원인 미상. 추가 확인 필요.",
}

ACTION_TEMPLATES = {
    "Normal": "정상 출하 진행",
    "Filter overuse": "Filter 교체 및 재검사",
    "Bath temperature drift": "온도 센서 점검 및 Recipe 확인",
    "Chemical concentration deviation": "약액 농도 재측정 및 교체",
    "DI water quality issue": "DI Water 공급 계통 점검",
    "Flow rate instability": "Flow rate 및 Nozzle 점검",
    "Drying condition issue": "Spin Dry Recipe 조정 후 재작업",
    "Carrier contamination": "Carrier 세정 및 분리 관리",
    "Equipment condition issue": "설비 PM 실시 및 추적 검사",
    "Inspection tool variation": "검사 장비 Calibration 확인",
    "Unknown": "Hold 후 추가 분석 진행",
}


def generate_process_data(n_days: int = 30, lots_per_day: int = 12, seed: int = 42,
                          end_date: datetime | None = None) -> pd.DataFrame:
    """이상 패턴이 심어진 가상 공정 데이터를 생성한다. (기본 360행)"""
    rng = np.random.default_rng(seed)
    end_date = end_date or datetime.now()
    start_date = end_date - timedelta(days=n_days - 1)

    rows = []
    lot_seq = 0
    for d in range(n_days):
        date = start_date + timedelta(days=d)
        is_recent3 = d >= n_days - 3  # 최근 3일: FC-CLN-A01 Particle 급증 구간

        for _ in range(lots_per_day):
            lot_seq += 1
            lot_id = f"LOT-{date.strftime('%y%m%d')}-{lot_seq % 100:02d}"
            equipment = str(rng.choice(EQUIPMENTS))
            carrier = str(rng.choice(CARRIERS))
            tool = str(rng.choice(INSPECTION_TOOLS, p=[0.4, 0.35, 0.25]))
            stage = str(rng.choice(PROCESS_STAGES, p=[0.1, 0.25, 0.2, 0.2, 0.25]))
            product = str(rng.choice(PRODUCT_TYPES))

            params = _normal_params(rng)

            # --- 시나리오 결정 -------------------------------------------------
            label = "Normal"
            defect_type = "None"

            # 1) 최근 3일 FC-CLN-A01: Particle 급증 (설비 상태 이슈)
            if is_recent3 and equipment == "FC-CLN-A01" and rng.random() < 0.75:
                label = "Equipment condition issue"
                defect_type = "Particle"
                # Filter도 함께 노후화된 상황을 일부 반영
                if rng.random() < 0.5:
                    params["filter_usage_hours"] = round(float(rng.uniform(121, 160)), 1)
                    label = "Filter overuse"
            # 2) 특정 Carrier(CAR-07) 오염 패턴
            elif carrier == "CAR-07" and rng.random() < 0.65:
                label = "Carrier contamination"
                defect_type = str(rng.choice(["Surface Stain", "Particle"]))
            # 3) 일반 이상 시나리오 (약 30%)
            elif rng.random() < 0.30:
                scen = _scenarios(rng)
                idx = int(rng.integers(0, len(scen)))
                label, overrides, defects = scen[idx]
                params.update(overrides)
                defect_type = str(rng.choice(defects))

            # --- 불량 수량 계산 -----------------------------------------------
            if label == "Normal":
                defect_count = int(rng.poisson(0.8))
                defect_type = "None" if defect_count == 0 else str(
                    rng.choice([t for t in DEFECT_TYPES if t != "None"]))
                alarm_count = int(rng.poisson(0.2))
                rework = False
            else:
                defect_count = int(rng.poisson(9) + 3)
                alarm_count = int(rng.poisson(2) + (1 if rng.random() < 0.5 else 0))
                # 이상 발생이 곧바로 재작업으로 이어지는 것은 아님: 불량이 심각한 수준(18건 이상)
                # 이거나, 그 정도는 아니어도 낮은 확률(12%)로만 재작업 판정
                rework = bool(defect_count >= 18 or rng.random() < 0.12)

            # 4) 검사 장비 편차: INS-B01은 defect_count가 부풀려 집계되는 패턴
            if tool == "INS-B01":
                defect_count = int(round(defect_count * 1.6 + 1))
                if label == "Normal" and defect_count >= 4 and rng.random() < 0.6:
                    label = "Inspection tool variation"
                    defect_type = str(rng.choice(["Particle", "Water Mark"]))

            defect_rate = round(defect_count / LOT_SIZE, 4)

            rows.append({
                "date": date.strftime("%Y-%m-%d"),
                "lot_id": lot_id,
                "process_stage": stage,
                "equipment_id": equipment,
                "product_type": product,
                "carrier_id": carrier,
                **params,
                "inspection_tool": tool,
                "defect_type": defect_type,
                "defect_count": defect_count,
                "defect_rate": defect_rate,
                "rework_required": rework if label != "Normal" else False,
                "alarm_count": alarm_count,
                "operator_memo": MEMO_TEMPLATES.get(label, ""),
                "action_taken": ACTION_TEMPLATES.get(label, ""),
                "root_cause_label": label,
            })

    return pd.DataFrame(rows)


def generate_past_cases() -> pd.DataFrame:
    """과거 이상 대응 사례 데이터를 생성한다."""
    cases = [
        {
            "case_id": "CASE-001",
            "case_title": "Particle 불량 급증 - Filter 사용 시간 초과",
            "defect_type": "Particle",
            "process_stage": "Chemical Cleaning",
            "equipment_id": "FC-CLN-A01",
            "root_cause": "Filter overuse",
            "symptoms": "동일 설비에서 3일간 Particle 불량률 상승, filter_usage_hours 130시간 초과",
            "actions": "Filter 즉시 교체, 교체 주기 120→100시간 단축, 교체 후 Particle 검사 강화",
            "result": "Particle 불량률 0.8%→0.1% 감소, 재발 없음",
            "lesson_learned": "Filter 사용 시간을 실시간 모니터링 항목에 추가하고 교체 주기를 보수적으로 운영해야 함",
        },
        {
            "case_id": "CASE-002",
            "case_title": "Water Mark 증가 - Bath 온도 Drift",
            "defect_type": "Water Mark",
            "process_stage": "Chemical Cleaning",
            "equipment_id": "FC-CLN-B01",
            "root_cause": "Bath temperature drift",
            "symptoms": "Bath 온도가 관리 상한 근처에서 서서히 상승, Water Mark 불량 동반 증가",
            "actions": "온도 센서 점검 및 교정, Recipe 기준 온도 재확인, 온도 알람 기준 강화",
            "result": "온도 안정화 후 Water Mark 불량 정상 수준 복귀",
            "lesson_learned": "온도 Drift는 알람 전 단계에서 추세 감시로 조기에 발견해야 함",
        },
        {
            "case_id": "CASE-003",
            "case_title": "Metal Contamination 증가 - DI Water 품질 저하",
            "defect_type": "Metal Contamination",
            "process_stage": "DI Water Rinse",
            "equipment_id": "FC-CLN-A02",
            "root_cause": "DI water quality issue",
            "symptoms": "DI Water 비저항 17.5 MΩ·cm 미만으로 저하, Metal Contamination 및 Water Mark 동반 증가",
            "actions": "DI Water 공급 계통 점검, 이온교환수지 교체, 저하 시간대 처리 Lot 전수 재검사",
            "result": "비저항 18.0 이상 회복, 해당 시간대 Lot 2건 재작업 후 출하",
            "lesson_learned": "DI Water 비저항 트렌드를 Lot 데이터와 연계해 모니터링해야 함",
        },
        {
            "case_id": "CASE-004",
            "case_title": "Chemical Residue 증가 - 유량 불안정",
            "defect_type": "Chemical Residue",
            "process_stage": "DI Water Rinse",
            "equipment_id": "FC-CLN-B02",
            "root_cause": "Flow rate instability",
            "symptoms": "Rinse 유량이 기준 하한 이하로 간헐적 저하, 약액 잔류성 불량 증가",
            "actions": "Flow rate 센서 점검, Nozzle 막힘 확인 및 세척, 배관 압력 점검",
            "result": "유량 안정화 후 Chemical Residue 불량 소멸",
            "lesson_learned": "유량 순간 변동은 평균값으로는 놓치기 쉬워 변동폭 감시가 필요함",
        },
        {
            "case_id": "CASE-005",
            "case_title": "Drying Mark 증가 - Spin Dry 조건 이탈",
            "defect_type": "Drying Mark",
            "process_stage": "Spin Dry",
            "equipment_id": "FC-CLN-A01",
            "root_cause": "Drying condition issue",
            "symptoms": "spin_dry_rpm 2700 수준으로 저하, drying_time_sec 50초 미만, Drying Mark 다발",
            "actions": "Spin Dry RPM 및 건조 시간 Recipe 기준 복원, 모터 상태 점검, 대상 Lot 재작업",
            "result": "Recipe 복원 후 Drying Mark 불량 정상화",
            "lesson_learned": "건조 조건은 RPM과 시간을 함께 봐야 하며 Recipe 변경 이력 관리가 중요함",
        },
        {
            "case_id": "CASE-006",
            "case_title": "Organic Residue 증가 - Chemical 농도 이탈",
            "defect_type": "Organic Residue",
            "process_stage": "Chemical Cleaning",
            "equipment_id": "FC-CLN-A02",
            "root_cause": "Chemical concentration deviation",
            "symptoms": "약액 농도가 기준 하한 이하로 저하되어 세정력 부족, 유기물 잔류 증가",
            "actions": "약액 농도 재측정, 약액 전량 교체, 자동 보충 시스템 점검",
            "result": "농도 정상화 후 Organic Residue 불량 감소",
            "lesson_learned": "약액 수명 관리와 농도 자동 측정 주기를 함께 점검해야 함",
        },
        {
            "case_id": "CASE-007",
            "case_title": "특정 Carrier 사용 Lot의 Surface Stain 증가",
            "defect_type": "Surface Stain",
            "process_stage": "Final Surface Inspection",
            "equipment_id": "FC-CLN-B01",
            "root_cause": "Carrier contamination",
            "symptoms": "특정 carrier_id 사용 Lot에서만 Surface Stain 불량률 반복 상승",
            "actions": "해당 Carrier 사용 중지 및 정밀 세정, Carrier별 불량 이력 추적 체계 도입",
            "result": "Carrier 교체 후 해당 패턴 소멸",
            "lesson_learned": "Carrier 단위 이력 추적이 없으면 오염원 식별이 늦어짐",
        },
        {
            "case_id": "CASE-008",
            "case_title": "특정 검사 장비에서만 불량 증가 - Inspection Tool 편차",
            "defect_type": "Particle",
            "process_stage": "Final Surface Inspection",
            "equipment_id": "FC-CLN-B02",
            "root_cause": "Inspection tool variation",
            "symptoms": "동일 조건 Lot인데 특정 검사 장비에서만 defect_count가 1.5배 이상 높게 집계",
            "actions": "검사 장비 Calibration 실시, 표준 시료 교차 검증, 판정 기준 재정렬",
            "result": "장비 간 집계 편차 해소, 과검 Lot 재판정",
            "lesson_learned": "불량 증가가 실제 공정 이상인지 검사 편차인지 항상 교차 확인해야 함",
        },
        {
            "case_id": "CASE-009",
            "case_title": "Water Mark 산발 발생 - 건조 전 잔류 수분",
            "defect_type": "Water Mark",
            "process_stage": "Spin Dry",
            "equipment_id": "FC-CLN-A01",
            "root_cause": "Drying condition issue",
            "symptoms": "DI Water Rinse 후 건조 시간이 짧아 표면 잔류 수분에 의한 Water Mark 발생",
            "actions": "건조 시간 연장, Rinse-건조 간 대기 시간 단축, N2 Blow 조건 추가",
            "result": "Water Mark 발생률 유의미하게 감소",
            "lesson_learned": "린스와 건조는 연결된 공정으로 함께 최적화해야 함",
        },
        {
            "case_id": "CASE-010",
            "case_title": "Metal Contamination 산발 - 약액 과농도",
            "defect_type": "Metal Contamination",
            "process_stage": "Chemical Cleaning",
            "equipment_id": "FC-CLN-B01",
            "root_cause": "Chemical concentration deviation",
            "symptoms": "약액 농도 기준 상한 초과, 표면 금속 오염성 불량 검출",
            "actions": "약액 희석 및 농도 재조정, 자동 보충 로직 수정, 해당 Lot 재세정",
            "result": "재세정 후 전 Lot 검사 통과",
            "lesson_learned": "농도는 낮을 때뿐 아니라 높을 때도 품질 이슈를 유발함",
        },
    ]
    return pd.DataFrame(cases)


def ensure_data_files(data_dir: str = "data", force: bool = False):
    """샘플 데이터 파일이 없으면 생성한다. 앱 최초 실행 시 자동 호출된다."""
    os.makedirs(data_dir, exist_ok=True)
    process_path = os.path.join(data_dir, "sample_process_data.csv")
    cases_path = os.path.join(data_dir, "past_cases.csv")

    if force or not os.path.exists(process_path):
        generate_process_data().to_csv(process_path, index=False, encoding="utf-8-sig")
    if force or not os.path.exists(cases_path):
        generate_past_cases().to_csv(cases_path, index=False, encoding="utf-8-sig")
    return process_path, cases_path


if __name__ == "__main__":
    # 스크립트로 직접 실행하면 프로젝트 루트 기준으로 데이터를 재생성한다.
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p, c = ensure_data_files(os.path.join(root, "data"), force=True)
    print(f"생성 완료: {p}, {c}")
