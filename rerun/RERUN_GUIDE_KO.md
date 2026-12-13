[Home](../README.md) · [변경·영향 보고서](../docs/fix_candidate/CHANGE_IMPACT_REPORT_KO.md)

# 전체 재실험 안내 (재실험 전 수정 후보)

> **2026-12-13 추가.** 원실험 재현용 계획(`rerun_plan.json`)과 그 준비 검사는 그대로 두었고 여전히 미완료다.
> 이와 별도로, 빠진 설정마다 출처 등급을 붙여 재구성한 새 계획(`rerun/reconstructed/plan.json`)으로
> 24개 운전을 실행했다. 이것은 원실험의 복원이나 재현이 아닌 새 실험이다.
> [재구성 설정 신규 실험](../results_reconstructed/README.md) 참고.
>
> 그 실험의 원시 로그 72개는 브랜치 `data/recon24_20261213`에 있고, 다시 실험할 때는 같은 설정을 현재 검사 코드로
> 다시 고정한 `rerun/reconstructed/plan_v2.json`을 쓴다. Python은 3.12.3을 쓴다.

**준비 상태: 미완료.** 실행 계획, 실행기, 후속 분석은 고정했고 짧은 개발 운전으로 실행 경로를
확인했다. 그러나 원실험 자료(study `source_copy/`, 적용 설정, 원본 `block_design.json`)를 검토
시점(2026-12-11)에 확보하지 못했고, 적용 설정 일부가 이 저장소에 없다. 실행 가능 판정(§3)이 통과하기
전에는 이 계획으로 실행한 결과를 "원실험의 정확한 재현"이라고 부르지 않고 **설정을 재구성한 새
실험**으로 표시한다. 실행 가능 판정이 통과해도 그것은 입력이 완전하고 일관적이라는 뜻이며, 원래 출력과
같다는 뜻은 아니다. 이 문서는 평가 결과를 보기 전에 실행 계획을 고정하기 위한 것이다.

## 1. 하나의 설정과 하나의 진입점

| 파일 | 역할 |
|---|---|
| [rerun_plan.json](rerun_plan.json) | 재실험 설정 전체. 각 값에 `confirmed`(저장소의 기계 판독 기록), `documented`(R2 원고·보충자료 본문), `assumed`(공개 스냅샷 값이나 이번 선택), `missing` 표시 |
| [code/rerun_study.py](../code/rerun_study.py) | 준비 판정(문서 목록 점검과 실행 가능 판정을 분리)과 episode별 설정 overlay 작성 |
| [code/rerun_runner.py](../code/rerun_runner.py) | 계획 + overlay → 엔진 설정 → 운전 → 파일. 블록별 정상·누설 쌍을 같은 외생 입력으로 실행하고 관측·truth·사건·명령과 해시 manifest를 `rerun_outputs/`에 쓴다. 경보는 계산하지 않는다(기록 전용) |
| [code/followup_analysis.py](../code/followup_analysis.py) | 새 운전 기록의 후속 실험 분석(§4 규칙 1–8). R2 경로(`reproduce_analysis.py`)와 별도 |
| `simulator_source/` | 수정 후보 실행본(엔진은 이 한 곳에만 있다) |
| [data/episode_metadata.csv](../data/episode_metadata.csv) | 12개 정상–누설 쌍의 시드, 기저 명령, 누설 시작, 진행시간, 누설계수 |

## 2. 환경과 명령

```bash
python3.12 -m venv .venv && . .venv/bin/activate   # Python 3.12.3
python -m pip install -r requirements-lock.txt
python -c "import iapws; print(iapws.__version__)"   # 1.5.5 확인

# 준비 판정 (실행 가능 판정이 실패하면 종료 코드 2, 실패 사유 목록 출력)
python -B code/rerun_study.py --plan rerun/rerun_plan.json --check

# 짧은 개발 운전 (설정 재구성 개발 운전; 재정의 값은 manifest에 기록)
python -B code/rerun_runner.py --profile dev --blocks D1,E1 --horizon-s 600 \
    --onset-s 200 --progression-s 300 --out rerun_outputs/dev/smoke
# 후속 분석 (창·지속조건을 짧은 운전에 맞춰 축소한 개발 확인용 값)
python -B code/followup_analysis.py --runs rerun_outputs/dev/smoke --out rerun_outputs/dev/smoke/analysis \
    --start-s 120 --window-s 60 --persist-s 60 --renotify-s 180

# 논문용 24개 운전 (실행 가능 판정이 통과할 때만 실행됨; 이 PR에서는 실행하지 않음)
# python -B code/rerun_runner.py --profile study --blocks D1,...,E8 --out rerun_outputs/study/<run>

# episode별 overlay 24개와 readiness.json 작성 (보존 디렉터리에는 쓰지 않음)
python -B code/rerun_study.py --plan rerun/rerun_plan.json --emit-overlays --out rerun_overlays

# 수정 후보 회귀시험
cd simulator_source && PYTHONPATH=src python -m pytest -q tests/test_fix_candidate_regressions.py tests/test_fix_candidate_transfer.py tests/test_fix_candidate_review2.py
```

출력 경로 약속: 실행기는 `rerun_outputs/` 아래에만 쓰며(그 밖의 경로는 거부), episode마다
`<episode>.parquet`(time, truth/*, obs/*, meta/*, label/*), `<episode>.engine_config.json`,
`<episode>.provenance.json`(설정값별 상태: confirmed/documented/assumed/base_config/dev_override)과
`run_manifest.json`(코드 커밋과 작업트리 상태, 엔진·분석 코드 해시, 계획 해시, 재정의, 파일 해시)을
쓴다. `rerun_outputs/`와 `private_inputs/`는 `.gitignore`에 있어 공개 커밋에 들어가지 않는다. `results/`, `results_archived/`, `figures/`, `data/`에는 쓰지
않는다. 기존 R2 통계는 덮어쓰지 않는다.

## 3. 부족 자료 (준비 미완료의 이유)

| 필요한 것 | 상태 | 있어야 할 곳 |
|---|---|---|
| study `source_copy/`와 적용 설정 | 없음 | `observable_baseline_study_20260915T215200Z_be142b32.zip` |
| 부하·센서·고장 stream ID | 없음 | 원본 `data/block_design.json` (`PUB053_Manuscript_Package_R2.zip`) |
| 증기밸브 부하 테이프 | 없음 | 적용 설정 |
| 압력·수위 보호 한계 | 없음 | 적용 설정 |
| 센서 채널별 갱신 주기 | 가정(2 s) | 적용 센서 설정 |
| 기계 판독 센서표(네 제어 채널) | 문서명만 있음(실행 불가) | 적용 센서 설정 |
| study 엔진 파일 목록과 해시 | 없음 | study `source_copy/` |
| 관측·trace NPZ 48개 | 없음 | `data/observations/`, `data/traces/` |

원자료 확보 상태: **검토 시점(2026-12-11)에 얻지 못함**. 이 문구는 `rerun_plan.json`의
`original_materials_status`에도 기록되어 준비 판정 출력에 나온다.

### 문서 목록 점검과 실행 가능 판정

- 문서 목록 점검(`document_check`): 설정마다 상태가 무엇인지 나열한다. 모두 confirmed/documented여도
  실행 가능하다는 뜻이 아니다.
- 실행 가능 판정(`executable_check`): 다음이 모두 성립해야 통과한다. assumed·missing 없음; confirmed와
  documented 설정의 출처가 저장소의 실제 문서로 해석됨; 값이 null이 아님; 형식·범위 검사(보호 한계의
  수치·수위 범위, 블록별 정수 stream ID, 블록별 부하 테이프의 파일 존재·SHA-256 형식과 내용 해시·시간축·값,
  네 제어 채널 센서표, study 엔진 파일의 존재·해시와 후보 엔진 대응 파일과의 동일성); 메타자료와
  계획의 dt·운전시간 일치; `data/episode_metadata.csv`와 `data/block_design.json`의 시드·누설 시작·진행시간·
  누설계수 일치; 원자료 ZIP이 존재하고 비어 있지 않으며 읽을 수 있고 필요한 구성원을 담고 기록된
  SHA-256과 같음. 빈 파일, null 값, 없는 출처, 메타자료 불일치는 실패한다(`code/test_rerun_plan.py`).
- 판정 결과의 `reproduction_class`는 통과 시 "원래 설정을 회수한 PUB053 설계의 재실행", 실패 시
  "PUB053 재실행으로 실행할 수 없음; 모든 운전은 설정 재구성 새 실험"이다.

### 실행기가 받는 입력 형식

판정이 보는 값과 실행기가 쓰는 값은 같다(`code/rerun_study.py`, `code/rerun_runner.py`). 다른 형식은 실행 불가다.

| 설정 | 형식 | 실행기에서 쓰는 곳 |
|---|---|---|
| `load_realization` | `{블록: {path, sha256, time_column, value_column, interpolation}}`. CSV, 0 s부터 운전시간 이상, 시간 순증가, 값 0–1, interpolation은 `previous` 또는 `linear` | `scenario.type: tape`. 테이프가 있으면 부하 stream ID는 기록만 |
| `exogenous_stream_ids` | `{블록: {load, sensor, fault}}`, 음이 아닌 정수 | load → 테이프가 없을 때 부하 시드, sensor → `sim.sensor_seed`, fault → 기록만(누설 법칙에 난수 없음). 원 생성기 상태와 같은지는 확인하지 않음 |
| `sensor_table` | `{채널: {tau_s, noise_std, dropout_p, range_min, range_max, ...}}`, 채널은 drum_level, drum_pressure, steam_flow, feedwater_flow | 공개 기본 설정의 `sensors.<채널>`에 병합해 적용. 준비 검사와 실행기는 같은 함수(`effective_sensor_config`)로 병합 뒤 실제 설정(범위 관계, 값 범위, 샘플 주기)을 검사한다. 표에 없는 값은 기본 설정에서 상속되며 출처에 `base_config`로 남는다 |
| `study_engine_patches` | `[{path, sha256, target}]`, target은 `simulator_source/src` 아래 파일 | 후보 엔진 파일과 바이트 단위로 같아야 study 프로필 실행. 다르면 실행 불가로 보고하고 자동으로 덮어쓰지 않음 |

값이 없으면 개발 운전은 가정 값(공개 load-follow 부하와 plant 시드, 공개 기본 센서와 가정 급수 센서)을 쓰고
`<episode>.provenance.json`에 assumed로 남긴다. study 프로필은 판정이 통과해야만 실행하며 `run_manifest.json`에
엔진 파일별 해시를 남긴다. 쌍 운전은 시간 격자, 부하 명령, 센서 난수 추출 전체의 개수와 해시가 정상·누설 운전에서
같아야 하며 다르면 멈춘다.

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
- 누설 진행도 임계값은 기록만 하며 구동기 명령에는 작용하지 않는다. 기존 공정 보호와 제어기·센서 상태 관련 보호(`ProcessSafetyMonitor`: 수위·압력 한계, 급수 저유량, 제어기 포화 시간 초과, 센서 품질 불량 경보)는 유지한다.
  센서 품질 불량은 기본 설정에서 경보(명령 0.95 제한)이며 정지 조건은 아니다(`trip_on_sensor_bad_quality` 기본값 false).
  누설 진행도 경보·정지(진행도 0.7·1.0)는 누설 일정에서 나온 값이므로 실행기가 `safety.fault_progress_actuation: false`로 두어 명령에 작용하지 않게 하고
  기록(`*_progress_alarm_t=`, `*_progress_trip_t=`, `meta/fault_progress_*_count`)만 남긴다.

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
6a. 노출 끝은 모든 운전(개발 정상 포함)에 대해 특징 재구성 전에 계산하고, 기록을 그 시각에서 자른 뒤 기준 적합,
   분산 추정, 임계값, 정상 경보 수와 노출시간, 감시 시작 전 경보 수를 계산한다. 노출 끝 뒤의 자료는 어떤 값에도
   들어가지 않는다. 경계 행: 보호 정지·적용영역 이탈 시각의 행은 제외(t < 끝), 운전 종료이면 마지막 행 포함.
   같은 시각이면 보호 정지, 적용영역 이탈, 운전 종료 순으로 우선한다. 따라서 마지막 행에서 정지나 이탈이 처음
   생기면 그 행은 제외되고, 그 행의 경보는 탐지가 아니며, 그 행에서 끝나는 사건 지속 확인은 미확정이다. 기록
   절단과 블록 판정은 같은 규칙(`exposure_end`, `inside_interval`)을 쓴다.
6b. 개발 정상 운전의 감시 가능 행이 10개 미만이면 분석을 명시적으로 멈춘다(`InsufficientDevelopmentData`).
6c. 기능 사건은 120 s 지속 전체가 노출 구간 안에서 확인될 때만 관측으로 본다. 구간 밖에 있거나 확인 전에
   구간이 끝나면 사건 미관측(`event_not_observed` 또는 `event_unconfirmed_at_exposure_end`)이고 선행시간을 내지 않는다.
7. 동일 블록의 경보 시각 차이와 개발·평가를 나눈 정상 경보 건수를 함께 보고한다.
8. 사후 경보 정책(P1·P2·P3)은 최초 경보 분석으로 한정한다. 반복 경보와 통합 cooldown은 별도 검증 전까지
   보고하지 않는다.

구현: `code/followup_analysis.py`. 블록·감시기/정책별 `followup_blocks.csv`에 상태(detected,
not_detected, censored_protection_trip, censored_domain_exit), 노출 끝과 사유, 첫 경보, 지연, 사건
시작·확정, 선행시간(음수 허용), 사건 관측 여부, 누설 시작 전 경보 수, 그리고 경보 시각 행에서 읽은
`truth/m_leak`(kg/s), `truth/steam_flow`(kg/s), 그 비, `truth/drum_pressure`(bar)를 쓴다. 기록 시각과
경보 시각은 같은 격자이므로 근사하지 않는다. `followup_summary.csv`는 블록 수·탐지 수·미탐지 수·중도절단
수를 함께 쓰고 지연 통계는 "탐지 블록만"으로 표시한다. 정상 경보는 개발·평가를 나눠
`followup_normal_summary.csv`에 쓴다. 감시 입력은 조건화된 관측(`meta/obs_held_*`, `meta/obs_available_*`)만
쓰며 이 열이 없으면 원시 관측으로 대체하지 않고 멈춘다. 사용 불가 행은 점수가 NaN이고 지속조건을
끊는다. 세 정책의 임계값과 조합 순서는 `followup_definitions.json`에 따로 적는다: P1은 max(zF, zD)에
θ_C 후 지속, P2는 zF·zD에 각각 θ_C·지속 후 OR, P3은 zF에 θ_F, zD에 θ_D·각각 지속 후 OR.

기존 E5의 중도절단이나 기존 8/8 탐지가 재실험에서 그대로 나와야 한다는 조건은 없다.

## 5. 결과를 본 뒤 바꾸지 않는 것

임계값, 제어 이득, 시드, 블록 구성, 제외 사례, 위 분석 정의. 바꿔야 한다면 바꾼 이유와 시각을
기록하고 바꾸기 전 결과도 함께 남긴다.

## 6. 실행 순서 (자료 확보 후)

1. study `source_copy/`와 이 브랜치의 `simulator_source/` 차이를 비교하고, 수정 항목 A–E가 이미
   들어 있는지 판정한다.
2. `rerun_plan.json`의 `assumed`·`missing` 항목을 적용 설정으로 채우고 `--check`가 종료 코드 0을 내는지
   확인한다.
3. `rerun_runner.py --profile dev`로 짧은 개발 운전을 하고 `followup_analysis.py`로 로그 형식과 분석
   경로만 확인한다(결과 비교 금지).
4. `rerun_runner.py --profile study`로 24개 운전을 한 번에 실행하고 `rerun_outputs/`에 저장한다
   (실행 가능 판정 실패 시 실행기가 거부한다).
5. D1–D4 정상으로 보정 후 E1–E8 평가. 결과는 "수정 후보 재실험 결과"로 표시하고 R2와 나란히 둔다.
