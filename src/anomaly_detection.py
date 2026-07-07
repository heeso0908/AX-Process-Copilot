# -*- coding: utf-8 -*-
"""
ML 이상 탐지 모듈 (IsolationForest)
규칙 기반 Risk Score와 병행해, 라벨 없이도 공정 조건·검사 결과의 '평소와 다른 조합'을
탐지한다. 규칙이 정의하지 못한 패턴(복합 조건 이상)을 보완하는 역할이다.

- ml_anomaly       : IsolationForest가 이상치로 판정했는지 (True/False)
- ml_anomaly_score : 이상 정도를 0~100으로 정규화한 점수 (높을수록 평소 패턴과 다름)
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

# 학습에 사용하는 수치형 피처 (공정 조건 + 검사 결과)
ML_FEATURES = [
    "rinse_time_sec", "bath_temp", "chemical_concentration", "di_water_resistivity",
    "filter_usage_hours", "flow_rate", "spin_dry_rpm", "drying_time_sec",
    "defect_count", "defect_rate", "alarm_count",
]


def add_ml_anomaly(df: pd.DataFrame, contamination: float = 0.10,
                   random_state: int = 42) -> pd.DataFrame:
    """데이터프레임에 ml_anomaly, ml_anomaly_score 컬럼을 추가한다.

    contamination: 전체 중 이상치로 볼 비율(기본 10%). 데모 데이터 기준
    '선별된 소수'가 유지되도록 보수적으로 설정했다.
    """
    df = df.copy()
    features = [c for c in ML_FEATURES if c in df.columns]

    # 피처가 부족하거나 행이 너무 적으면 ML 탐지를 건너뛴다 (업로드 데이터 대비 방어)
    if len(features) < 5 or len(df) < 30:
        df["ml_anomaly"] = False
        df["ml_anomaly_score"] = 0.0
        return df

    X = df[features].apply(pd.to_numeric, errors="coerce")
    X = X.fillna(X.median(numeric_only=True))
    Xs = StandardScaler().fit_transform(X)

    model = IsolationForest(
        n_estimators=200, contamination=contamination, random_state=random_state,
    )
    pred = model.fit_predict(Xs)          # -1: 이상치, 1: 정상
    raw = -model.decision_function(Xs)    # 클수록 이상

    # 0~100 정규화 (min-max). 전부 동일 값이면 0 처리.
    span = raw.max() - raw.min()
    score = (raw - raw.min()) / span * 100 if span > 0 else np.zeros(len(raw))

    df["ml_anomaly"] = pred == -1
    df["ml_anomaly_score"] = np.round(score, 1)
    return df
