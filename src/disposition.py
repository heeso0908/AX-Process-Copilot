# -*- coding: utf-8 -*-
"""
처분(Disposition) 제안 모듈
불량이 발생한 Lot을 무조건 재작업하거나 폐기하는 대신, 기능/신뢰성에 미치는 영향이
작은 외관성 불량은 등급을 하향해 하위 스펙 고객사向으로 출하하는 방안도 수율 방어
관점에서 함께 검토할 수 있다.

이 모듈이 제시하는 결과는 확정 처분이 아니라 "검토 후보"다. 실제 처분 기준(고객사별
등급 매트릭스, 계약 스펙 등)은 사업장 운영 방침에 따라 달라지므로 최종 판단은
품질/영업 부서와의 협의를 통해 이루어져야 한다.
"""

import pandas as pd

# 외관성 불량: 기능/신뢰성 영향이 상대적으로 작아 등급 하향으로 구제 가능성이 있는 유형
COSMETIC_DEFECTS = {"Water Mark", "Surface Stain", "Drying Mark"}

SCRAP_DEFECT_COUNT = 25    # 이 수준 이상이면 재작업보다 폐기(Scrap) 검토
DOWNGRADE_MIN_COUNT = 3    # 이 수준 이상의 외관성 불량이면 등급 하향 검토 대상


def suggest_disposition(row: pd.Series) -> tuple[str, str]:
    """Lot 1건의 처분 제안(카테고리, 근거 문장)을 반환한다. (확정 처분 아님, 검토 후보)"""
    rework = bool(row.get("rework_required", False))
    count = row.get("defect_count", 0)
    dtype = row.get("defect_type", "None")

    if rework and count >= SCRAP_DEFECT_COUNT:
        return ("Scrap 검토",
                f"불량 수량이 {int(count)}건으로 매우 많아 재작업으로도 품질 회복이 어려울 "
                f"가능성이 있습니다. 폐기(Scrap) 여부를 검토하세요.")
    if rework:
        return ("재작업",
                "재작업 필요 기준에 해당합니다. 재작업 후 재검사를 거쳐 정상 출하를 목표로 하세요.")
    if dtype in COSMETIC_DEFECTS and count >= DOWNGRADE_MIN_COUNT:
        return ("등급 하향 판매 검토",
                f"{dtype}는 외관성 불량으로 기능/신뢰성에 미치는 영향이 상대적으로 작습니다. "
                f"재작업 대신 하위 스펙 고객사向 등급 하향 판매를 검토하면 수율 손실을 줄일 수 "
                f"있습니다. (최종 등급 기준은 품질/영업 부서 협의 필요)")
    return ("정상 출하 (모니터링)", "현재 기준으로는 정상 출하 가능하며, 불량 추이만 모니터링하면 됩니다.")


def add_disposition(df: pd.DataFrame) -> pd.DataFrame:
    """데이터프레임에 disposition, disposition_reason 컬럼을 추가한다."""
    df = df.copy()
    results = df.apply(suggest_disposition, axis=1)
    df["disposition"] = results.apply(lambda t: t[0])
    df["disposition_reason"] = results.apply(lambda t: t[1])
    return df
