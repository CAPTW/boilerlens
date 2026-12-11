[Home](../README.md) · [변경·영향 보고서](../docs/fix_candidate/CHANGE_IMPACT_REPORT_KO.md)

# 전체 재실험 안내 (재실험 전 수정 후보)

**준비 상태: 미완료.** 실행 계획과 진입점은 고정했지만, 원실험의 적용 설정 일부가 이 저장소에
없다. 아래 §3의 부족 자료가 채워지기 전에는 이 계획으로 실행한 결과를 "원실험의 정확한 재현"이라고
부르지 않는다. 이 문서는 평가 결과를 보기 전에 실행 계획을 고정하기 위한 것이다.

## 1. 하나의 설정과 하나의 진입점

| 파일 | 역할 |
|---|---|
| [rerun_plan.json](rerun_plan.json) | 재실험 설정 전체. 각 값에 `confirmed`(저장소의 기계 판독 기록), `documented`(R2 원고·보충자료 본문), `assumed`(공개 스냅샷 값이나 이번 선택), `missing` 표시 |
| [code/rerun_study.py](../code/rerun_study.py) | 준비 상태 점검과 episode별 설정 overlay 작성. 논문용 운전을 실행하지 않는다 |
| `simulator_source/` | 수정 후보 실행본(엔진은 이 한 곳에만 있다) |
| [data/episode_metadata.csv](../data/episode_metadata.csv) | 12개 정상–누설 쌍의 시드, 기저 명령, 누설 시작, 진행시간, 누설계수 |

## 2. 환경과 명령

```bash
python3.12 -m venv .venv && . .venv/bin/activate
python -m pip install -r requirements-lock.txt
python -c "import iapws; print(iapws.__version__)"   # 1.5.5 확인

# 준비 상태 점검 (부족 항목이 있으면 종료 코드 2)
python -B code/rerun_study.py --plan rerun/rerun_plan.json --check

# episode별 overlay 24개와 readiness.json 작성 (보존 디렉터리에는 쓰지 않음)
python -B code/rerun_study.py --plan rerun/rerun_plan.json --emit-overlays --out rerun_overlays

# 수정 후보 회귀시험
cd simulator_source && PYTHONPATH=src python -m pytest -q tests/test_fix_candidate_regressions.py tests/test_fix_candidate_transfer.py
```

출력 경로 약속: 재실험 궤적은 `rerun_outputs/observations/`, `rerun_outputs/traces/`, 분석은
`rerun_outputs/analysis/`에 쓴다. `results/`, `results_archived/`, `figures/`, `data/`에는 쓰지
않는다. 기존 R2 통계는 덮어쓰지 않는다.

## 3. 부족 자료 (준비 미완료의 이유)

| 필요한 것 | 상태 | 있어야 할 곳 |
|---|---|---|
| study `source_copy/`와 적용 설정 | 없음 | `observable_baseline_study_20260915T215200Z_be142b32.zip` |
| 부하·센서·고장 stream ID | 없음 | 원본 `data/block_design.json` (`PUB053_Manuscript_Package_R2.zip`) |
| 증기밸브 부하 테이프 | 없음 | 적용 설정 |
| 압력·수위 보호 한계 | 없음 | 적용 설정 |
| 센서 채널별 갱신 주기 | 가정(2 s) | 적용 센서 설정 |
| 관측·trace NPZ 48개 | 없음 | `data/observations/`, `data/traces/` |

study 실행본에 이번 수정과 같은 패치가 이미 있는지 먼저 비교한다. 이미 패치된 실행본에 같은
패치를 다시 적용하지 않는다. 자료를 얻으면 `rerun_plan.json`의 해당 항목을 `confirmed`로 바꾸고
출처(파일 이름과 SHA-256)를 적는다.

## 4. 실행 전에 고정하는 분석 정의

### 유지하는 연구 설정

- dt 2 s, 운전 21,600 s, 처음 60 s manual 후 cascade, 1,200 s부터 감시.
- 600 s 평균창과 600 s 지속조건, 경보 뒤 1,800 s 재통지 대기, 관측 결측은 최대 10 s 유지 후 사용 불가.
- 상태 감시기는 양측 120 s EWMA, 유량·명령 감시기는 단측 600 s 평균 잔차를 쓴다. 처리 창이 다르다는
  점을 결과 표에 함께 적는다.
- 기준과 임계값은 개발 D1–D4 정상 운전의 감시 구간만으로 보정하고, 평가 E1–E8에는 그대로 적용한다.
- 정상과 누설 운전은 블록 안에서 같은 외생 입력(부하·센서 stream)을 공유한다.
- 보호 동작은 모델 truth 기반 공정 보호만 쓴다. 미래 누설 진행도에 따른 oracle 보호는 넣지 않는다.

### 기능 저하 사건

적용 급수 명령 ≥ 0.95이면서 모델 내부 수위 ≤ 0.75 m가 120 s 지속되는 구간. **시작**은 조건이 처음
성립한 시각, **확정**은 시작 + 120 s다. 선행시간은 시작 기준으로 계산한다. 모델 내부 수위가 없으면
사건 평가를 하지 않고 그 사실을 보고한다(`reproduce_analysis.py`는 관측 수위로 대체하지 않는다).

### 분석 정의의 변경 (코드 결함 수정과 구분)

기존 R2와 달리 후속 실험의 주 탐지 지연은 다음 규칙을 쓴다. 이것은 결함 수정이 아니라
**분석 정의의 변경**이며, 재실험 전에 확정한다.

1. 주 지표는 평가 8개 블록 전체의 탐지 지연이다. 지연 = 누설 시작 뒤 첫 확정 경보 시각 − 누설 시작.
2. 첫 경보의 포함 여부를 기능 저하 발생 여부나 미래 사건 시각으로 정하지 않는다. 사건 뒤 경보도
   포함하고 선행시간은 음수로 둔다.
3. 노출은 감시 시작(1,200 s)부터 다음 중 가장 이른 시각까지다: 운전 종료(21,600 s), 보호 정지,
   모델 적용영역 이탈.
4. 미탐지: 노출 끝까지 경보가 없으면 지연을 "미탐지(노출 종료 시각에서 중도절단)"로 기록한다.
5. 사건 미발생: 선행시간을 계산하지 않고 "사건 미관측"으로 기록한다. 탐지 지연은 그대로 계산한다.
6. 보호 정지나 적용영역 이탈이 경보보다 먼저 오면 그 시각에서 중도절단하고 사유를 남긴다.
7. 동일 블록의 경보 시각 차이와 개발·평가를 나눈 정상 경보 건수를 함께 보고한다.
8. 사후 경보 정책(P1·P2·P3)은 최초 경보 분석으로 한정한다. 반복 경보와 통합 cooldown은 별도 검증 전까지
   보고하지 않는다.

기존 E5의 중도절단이나 기존 8/8 탐지가 재실험에서 그대로 나와야 한다는 조건은 없다.

## 5. 결과를 본 뒤 바꾸지 않는 것

임계값, 제어 이득, 시드, 블록 구성, 제외 사례, 위 분석 정의. 바꿔야 한다면 바꾼 이유와 시각을
기록하고 바꾸기 전 결과도 함께 남긴다.

## 6. 실행 순서 (자료 확보 후)

1. study `source_copy/`와 이 브랜치의 `simulator_source/` 차이를 비교하고, 수정 항목 A–E가 이미
   들어 있는지 판정한다.
2. `rerun_plan.json`의 `assumed`·`missing` 항목을 적용 설정으로 채우고 `--check`가 종료 코드 0을 내는지
   확인한다.
3. 개발 블록 D1의 정상 1개로 짧은 개발 운전을 하고, 사건·경보 로그 형식만 확인한다(결과 비교 금지).
4. 24개 운전을 한 번에 실행하고 `rerun_outputs/`에 저장한다.
5. D1–D4 정상으로 보정 후 E1–E8 평가. 결과는 "수정 후보 재실험 결과"로 표시하고 R2와 나란히 둔다.
