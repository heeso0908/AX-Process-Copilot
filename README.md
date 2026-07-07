# 🧭 AI Process Copilot

**반도체 Final Cleaning & Surface Inspection 공정 이상 대응 Copilot**

> 대주제: *AI와 함께, 인간의 가능성을 확장하다*
> 지정과제: *AI 전환 시대, 인간의 역량을 확장하는 디지털 서비스 개발*

---

## 1. 프로젝트 개요

AI Process Copilot은 반도체 출하 전 표면 품질 확보를 위한 **Final Cleaning & Surface Inspection 공정**에서 발생하는 품질 이상을 AI가 분석해 **원인 후보, 확인 체크리스트, 유사 사례, 조치 보고서**를 제공하는 제조 AX 서비스입니다.

AI가 공정 엔지니어의 판단을 **대체하는 것이 아니라**, 확인해야 할 근거와 다음 액션을 정리해 **엔지니어의 문제 해결 역량을 확장하는 Copilot** 형태로 구현했습니다.

## 2. 문제 정의

- Final Cleaning 공정의 표면 품질 이슈(Particle, Water Mark, Metal Contamination 등)는 **단일 원인으로 발생하지 않습니다.** 세정액 농도, Bath 온도, DI Water 품질, Filter 사용 시간, 유량, 건조 조건, Carrier 이력, 설비 상태가 복합적으로 영향을 줍니다.
- 이상/알람 발생 시 담당자가 여러 데이터를 직접 확인하고 과거 사례를 찾아 조치 방향을 정해야 하며, 이 과정에서 **담당자의 숙련도에 따라 대응 속도와 판단 기준이 달라집니다.**
- 신입 엔지니어는 "무엇부터 확인해야 하는지"를 아는 데 시간이 오래 걸립니다.

## 3. 선정 공정: 반도체 Final Cleaning & Surface Inspection

공정 흐름 (가정):

```
1. Pre-Rinse → 2. Chemical Cleaning → 3. DI Water Rinse → 4. Spin Dry → 5. Final Surface Inspection
```

각 Lot은 Final Cleaning을 거친 후 표면 품질 검사를 받으며, 검사 결과에 따라 불량 유형·불량 수량·재작업 필요 여부가 기록됩니다.

## 4. 서비스 핵심 가치

| 가치 | 설명 |
|---|---|
| 🔍 이상 징후를 빠르게 발견 | Lot별 Risk Score(0~100)와 High Risk 기준으로 확인 필요 Lot 즉시 파악 |
| 📊 원인 후보를 데이터 기반으로 정리 | 가능성 점수 + 판단 근거 + 확인할 데이터 + 우선 액션을 함께 제시 |
| 📝 조치 보고서를 자동 생성 | 현상 요약부터 재발 방지 제안까지 자동 작성, Markdown 다운로드 |

## 5. 주요 기능

1. **Home / 서비스 소개** — 서비스 개요, 대회 주제 연결, 공정 흐름 소개
2. **이상 알림 대시보드** — KPI 카드(전체 Lot/불량/평균 불량률/재작업/High Risk/**등급 하향 검토 후보**), 날짜별 추이, 설비별 불량률, 불량 유형 분포, 공정 조건 vs 불량률 산점도(관리 기준선 표시), Risk Score 순 High Risk Lot 테이블 + 한 줄 브리핑, **ML 이상 탐지(IsolationForest) 교차 확인 섹션** (High Risk는 규칙 조건 + Risk Score 50점 이상인 '선별된 소수'만 표시)
3. **원인 후보 분석** — Lot 선택 시 규칙 기반 원인 후보를 가능성 점수 순으로 제시 (Carrier 오염, Filter 초과 사용, 온도 Drift, 농도 이탈, DI Water 품질, 유량 불안정, 건조 조건, 설비 상태, 검사 편차), **처분(Disposition) 제안**(정상 출하 / 등급 하향 판매 검토 / 재작업 / Scrap 검토) 함께 표시
4. **AI 대응 체크리스트** — 현상 확인 → 데이터 확인 → 설비/세정/Carrier/DI Water/건조/검사 편차 확인 → 임시 조치(**처분 제안 반영**) → 재발 방지 → 보고·공유, 11단계 체크박스 + 진행률
5. **유사 사례 검색** — 과거 사례와의 규칙 기반 유사도 점수 계산, 상위 3개 사례 + 현재 Lot 적용 시사점
6. **조치 보고서 자동 생성** — 8개 섹션 보고서 자동 생성(**처분 제안 근거 포함**), 화면 출력 + Markdown 다운로드 + `output/reports/` 저장, **조치 확정 시 과거 사례 DB(past_cases.csv)에 자동 등록하는 피드백 루프**
7. **데이터 업로드 / 샘플 데이터 확인** — CSV 업로드(필수 컬럼 검증 및 친절한 안내), 미리보기·컬럼 설명·기본 통계량, 샘플 데이터 재생성

## 6. 사용 데이터 설명

실제 데이터가 없는 환경을 가정해 **가상 데이터 생성기**(`src/data_generator.py`)로 360행의 Lot 단위 공정 데이터를 생성합니다. 앱 최초 실행 시 자동 생성됩니다.

- `data/sample_process_data.csv` — Lot별 공정 조건 + 검사 결과 (date, lot_id, 공정 조건 8종, 검사 결과, 원인 라벨 등 23개 컬럼)
- `data/past_cases.csv` — 과거 이상 대응 사례 10건 (증상/원인/조치/결과/교훈)

**의도적으로 심은 이상 패턴:**

- 최근 3일간 FC-CLN-A01에서 Particle 불량 증가
- 특정 Carrier(CAR-07) 사용 Lot의 defect_rate 증가
- filter_usage_hours > 120h → Particle / Chemical Residue 증가
- bath_temp 기준(23~27℃) 이탈 → Water Mark / Surface Stain 증가
- chemical_concentration 기준(0.95~1.05) 이탈 → Organic Residue / Metal Contamination 증가
- di_water_resistivity < 17.5 MΩ·cm → Metal Contamination / Water Mark 증가
- spin_dry_rpm 저하 또는 drying_time_sec 부족 → Drying Mark 증가
- flow_rate 기준(45~55 LPM) 이탈 → Chemical Residue 증가
- 검사 장비 INS-B01에서만 defect_count가 높게 집계되는 검사 편차 패턴

## 7. 실행 방법

```bash
# 1) 의존성 설치
pip install -r requirements.txt

# 2) 앱 실행 (샘플 데이터는 최초 실행 시 자동 생성됨)
streamlit run app.py
```

브라우저에서 `http://localhost:8501` 이 자동으로 열립니다.

샘플 데이터를 수동으로 재생성하려면:

```bash
python src/data_generator.py
```

## 8. 화면 구성

```
사이드바 메뉴
├── 🏠 Home / 서비스 소개
├── 🚨 이상 알림 대시보드      ← KPI + 추이/분포 차트 + High Risk Lot
├── 🔎 원인 후보 분석          ← Lot 선택 → 원인 후보(점수/근거/액션)
├── ✅ AI 대응 체크리스트      ← 11단계 체크박스 + 진행률
├── 📚 유사 사례 검색          ← 유사도 상위 3개 사례 + 시사점
├── 📝 조치 보고서 자동 생성    ← 8개 섹션 보고서 + 다운로드
└── 📂 데이터 업로드 / 샘플 데이터
```

## 9. AI 활용 방식

현재 MVP는 **외부 API Key 없이 동작하는 규칙 기반 분석 + 템플릿 생성** 방식입니다.

- **이상 탐지**: 통계 기준(평균+2σ) + 관리 기준(SPEC) 이탈 규칙으로 Risk Score(0~100) 산출. High Risk는 규칙 조건 충족 + Risk Score 50점 이상인 Lot만 선별
- **ML 이상 탐지**: scikit-learn **IsolationForest**가 라벨 없이 공정 조건·검사 결과의 '평소와 다른 조합'을 탐지 (`src/anomaly_detection.py`). 규칙이 놓친 복합 이상 패턴을 교차 확인
- **사례 축적 피드백 루프**: 보고서 확정 시 수행 조치·결과·교훈을 past_cases.csv에 새 사례로 등록 → 이후 유사 사례 검색에 즉시 반영 (쓸수록 똑똑해지는 사례 DB)
- **처분(Disposition) 제안**: 불량을 무조건 재작업/폐기로 보내지 않고, 기능/신뢰성 영향이 작은 외관성 불량(Water Mark, Surface Stain, Drying Mark 등)은 등급 하향 판매로 수율을 지키는 방안도 검토 후보로 제시 (`src/disposition.py`). **확정 처분이 아닌 검토 후보**이며, 최종 등급 기준은 사업장 운영 방침에 따라 품질/영업 부서와 협의가 필요함을 명시
- **원인 후보 분석**: 공정 조건 이탈 + 주변 Lot 패턴(동일 설비/Carrier/검사장비)의 규칙 기반 추론
- **유사 사례 검색**: 불량 유형/원인/공정/설비 일치 기반 유사도 점수
- **보고서 생성**: 분석 결과를 신입 엔지니어도 이해할 수 있는 문장 템플릿으로 조립

**LLM 확장 포인트**: `src/root_cause_analysis.py`의 `analyze_lot_with_llm()`, `src/report_generator.py`의 `generate_report_with_llm()` 함수가 분리되어 있어, OpenAI/Gemini/Claude API Key만 연결하면 규칙 기반 분석 결과를 컨텍스트로 넘겨 자연어 품질을 높이는 방식으로 확장할 수 있습니다.

## 10. 기대 효과

- **담당자 숙련도에 따른 대응 편차 감소** — 누구나 같은 기준과 순서로 확인
- **이상 발생 시 초기 판단 시간 단축** — 원인 후보와 확인 항목이 즉시 정리됨
- **과거 사례 기반의 재발 방지 지원** — 유사 사례의 조치와 교훈을 바로 참조
- **신입 엔지니어 온보딩 지원** — 체크리스트가 숙련자의 사고 순서를 학습 자료로 제공
- **제조 현장 의사결정의 표준화** — 보고서 형식과 판단 근거의 일관성 확보
- **Final Cleaning 공정의 표면 품질 이슈 대응력 향상**
- **데이터 기반으로 확인 항목과 조치 방향을 정리하는 제조 AX 경험 제공**
- **수율 방어 옵션 확대** — 재작업/폐기 이분법 대신 등급 하향 판매 검토를 포함해 불필요한 폐기를 줄이는 판단 지원

## 11. 해커톤 주제와의 연결성

> **"AI와 함께, 인간의 가능성을 확장하다"**

이 서비스는 AI가 제조 엔지니어의 판단을 **대체하는 도구가 아닙니다.** 모든 분석 결과에는 "왜 그렇게 판단했는지"의 근거가 함께 제시되고, 최종 판단과 조치 결정은 항상 엔지니어가 수행합니다.

AI는 (1) 이상 징후를 먼저 발견하고, (2) 확인해야 할 근거를 정리하고, (3) 다음 액션을 제안함으로써 — **신입 엔지니어가 숙련자처럼, 숙련 엔지니어는 더 빠르게** 대응할 수 있도록 인간의 역량을 확장합니다. 이것이 "AI 전환 시대, 인간의 역량을 확장하는 디지털 서비스"로서의 제조 AX Copilot입니다.

---

## 파일 구조

```
project/
├── app.py                      # Streamlit 메인 앱 (7개 메뉴)
├── README.md
├── requirements.txt
├── data/
│   ├── sample_process_data.csv # 가상 공정 데이터 (360행, 자동 생성)
│   └── past_cases.csv          # 과거 사례 10건 (자동 생성)
├── src/
│   ├── data_generator.py       # 가상 데이터 생성 + 관리 기준(SPEC)
│   ├── risk_scoring.py         # Risk Score(0~100) / High Risk 판정 (규칙+50점 기준)
│   ├── anomaly_detection.py    # ML 이상 탐지 (IsolationForest)
│   ├── disposition.py          # 처분 제안 (재작업/등급 하향/Scrap 검토 후보)
│   ├── root_cause_analysis.py  # 규칙 기반 원인 후보 분석 (+LLM 확장 포인트)
│   ├── checklist_generator.py  # 11단계 대응 체크리스트 생성
│   ├── case_search.py          # 유사 사례 검색 (규칙 기반 유사도)
│   └── report_generator.py     # 조치 보고서 생성 (+LLM 확장 포인트)
└── output/
    └── reports/                # 생성된 보고서 저장 위치
```

※ 본 프로젝트의 데이터는 모두 가상으로 생성된 것이며, 특정 회사의 내부 용어나 실제 민감 데이터를 포함하지 않습니다.
