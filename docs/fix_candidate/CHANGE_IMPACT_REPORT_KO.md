[Home](../../README.md) · [Documentation](../README.md) · [재실험 안내](../../rerun/RERUN_GUIDE_KO.md)

# 재실험 전 수정 후보: 변경·영향 보고서

이 문서는 브랜치 `claude/boilerlens-fix-candidate`의 **재실험 전 수정 후보**를 한 곳에 정리한다.
검토 기준 커밋은 `dfa7332254696c0629d05bf4f8cc016521977e9b`, 보존 연구 릴리스는
`v1.0.6-pub053-r2`다. 이 브랜치는 논문용 24개 운전을 실행하지 않았고, `results/`의
**보존된 R2 결과**를 바꾸지 않았다.

## 1. 상태 요약

| 항목 | 상태 | 근거 |
|---|---|---|
| 수정 후보 자체 시험 | **완료** | 결함 A–F 재현(기준 코드 실패) 후 수정 코드 통과, 비회귀시험, 짧은 관측 피드백 통합 시험. §4 |
| 원실험 영향 확인 | **미확인** | 원실험 study `source_copy/`, 적용 설정, 관측·trace NPZ 48개가 작업공간에 없다. §5 |
| 전체 재실험 준비 | **미완료** | 실행 계획·진입점은 고정했으나 적용 설정 일부(외생 입력 stream ID, 보호 한계, study 패치)가 없다. [재실험 안내](../../rerun/RERUN_GUIDE_KO.md) |

공개 `simulator_source/`는 원실험 실행본이 아니다. 공개 기본값은 dt 1 s, truth feedback,
3,600 s이고, 연구 기록은 dt 2 s, obs feedback, 21,600 s다. 따라서 아래 재현 수치는 공개
코드의 동작에 대한 것이며, 원실험에 대한 영향은 §5에서 따로 판정한다.

## 2. 확인한 원실험 자료

| 자료 | 결과 |
|---|---|
| `observable_baseline_study_20260915T215200Z_be142b32.zip` (study `source_copy/`, 적용 설정) | 없음 |
| `PUB053_Manuscript_Package_R2.zip` (`data/block_design.json` 원본 포함) | 없음 |
| `data/observations/*.npz` 24개, `data/traces/*.npz` 24개 | 없음 |
| episode별 물리 매개변수·시드·부하·센서·고장 입력 이력 | 시드·기저 명령·누설 시작·진행시간·누설계수만 `data/episode_metadata.csv`에 있음. stream ID와 부하 테이프는 없음 |

찾아본 곳: 이 저장소, 연결된 Google Drive와 Gmail, claude.ai 프로젝트 파일. Drive에는 원고와
검토 문서만 있었다. 원자료가 없으므로 같은 패치를 study 실행본에 중복 적용했는지는 판단할 수
없다. 이 브랜치는 공개 스냅샷에만 수정을 적용했다.

## 3. 결함별 문제·재현·수정

재현 스크립트: `python -B code/dev_checks/repro_defects_a_to_f.py --src <simulator src> --json`.
기준 코드 결과는 [repro_baseline_dfa7332.json](repro_baseline_dfa7332.json), 수정 후보 결과는
[repro_fix_candidate.json](repro_fix_candidate.json)이다. 모두 개발 시험이며 논문 결과가 아니다.

### A. PID의 비유한 입력

- 문제: `PID(kp=0.7, ki=0.02, umin=0, umax=1)`, dt 2 s, 오차 `[0.1, NaN, 0.1, 0.1]`에서 기준
  출력은 `[0.074, 1, 1, 1]`이고 적분 상태가 NaN으로 남는다. dt가 NaN이면 1e-6 s로 조용히
  바뀌었다.
- 수정(`control/pid.py`): 비유한 오차나 비유한·0 이하 dt는 내부 상태를 바꾸지 않고 마지막 출력을
  유지한다(`INVALID_INPUT_POLICY = "hold_last_output"`). 결측을 0이나 정상값으로 바꾸지 않는다.
  복귀 첫 유효 입력에서는 미분항 기억을 초기화한다. `track()`도 비유한 값을 거부한다.
- 결과: 출력 `[0.074, 0.074, 0.078, 0.082]`, 적분 0.012로 유한.
- 관측→제어 경로(`sensors/conditioner.py`, `pipeline/step_loop.py`): obs feedback에서 제어기는
  직전 단계의 조건화된 관측만 받는다. 유효값은 그대로, 결측은 최대 10 s 동안 마지막 유효값을
  유지, 그 뒤에는 NaN(사용 불가)로 넘긴다. 사용 불가 입력에서 PID는 마지막 출력을 유지한다.
  이 정책은 코드에 명시한 제어 동작일 뿐 인증된 안전 정지 정책이 아니다.

### B. DP 수위의 결측과 품질

- 문제: 수위 `dropout_p=1`일 때 실제 0.85 m가 관측 1.5 m, 품질 `good`으로 바뀐다. 결측(NaN)이
  범위 clamp에서 상한으로 바뀌고 DP 파생 채널이 품질을 덮어썼다.
- 수정(`sensors/drum_level_dp.py`, `sensors/sensor_model.py`): clamp 전에 유효성 확인, 비유한
  값은 NaN을 유지. 기본 수위가 결측이거나 품질 불량이면 `drum_level`, `drum_level_dp_raw`,
  `drum_level_compensated`를 결측·`bad`로 둔다.
- 결과: NaN, `bad`. 정상 DP 측정은 기준과 같다(비회귀).

### C. dt 2 s에서 anti-windup 과보정

- 문제: 같은 PID를 매번 초기 상태로 시작할 때 오차 1, 2, 4의 첫 출력이 0.74, 0.52, 0.0이 된다.
  back-calculation 보정 `gain·dt·(u−raw)`가 dt 2 s에서 포화량보다 크게 되돌린다.
- 수정: 연속시간 back-calculation 이득을 정확한 이산화로 적용, `factor = 1 − exp(−gain·dt)`.
  보정량이 포화 초과분을 넘지 않는다. dt나 이득은 바꾸지 않았다.
- 결과: 0.74, 1.0, 1.0. 시험은 포화 진입·유지·회복과 오차 반전을 확인한다. 모든 PID 출력이
  오차에 단조라는 전역 조건은 시험으로 만들지 않았다.

### D. manual→cascade 전환

- 문제: cascade에서 외부 level PID 출력은 유량 설정 보정량인데, 전환 때 밸브 위치를 추적시켰다.
  공개 ab4 설정, dt 2 s, obs, 60 s manual 후 cascade 개발 시험에서 급수 명령이 0.5에서 0.513으로
  뛰고 계속 올랐다.
- 수정(`control/three_element.py`): 전략별 전환값을 나눴다. 단일요소는 밸브 위치, 2·3요소 auto는
  `(밸브 − 증기 피드포워드)/이득`, cascade는 `(q_f − q_s)/(trim 이득 · F_max)`로 외부 보정량을
  현재 유량과 맞춘다. 외부 적분을 무조건 0으로 만들지 않는다. 범위를 넘는 전환값은 clamp하고
  사건 로그에 남긴다. 입력이 결측이면 추적하지 않고 기록한다.
- 결과: 같은 개발 시험에서 급수 명령 0.500 유지(최대 변화 0.0047). 짧은 통합 시험 3개 통과.
- auto 모드: 공개 설정의 auto 3요소 모드는 급수 명령이 1.0에 고정되는 것을 확인했다. 이것은 공개
  설정의 이득·피드포워드 조합에서 생기는 포화이며, 연구 경로(manual→cascade)가 아니므로 수정하지
  않고 한계로 둔다. "auto 모드가 항상 완전 개방"이라는 일반 주장은 하지 않는다.

### E. 센서 필터의 실제 갱신 시간

- 문제: 1차 지연 필터가 실제 경과시간 대신 설정 sample period를 썼다. 실제 갱신 2 s, 설정 1 s,
  시정수 1 s이면 2 s 뒤 값이 0.632121(1 − e⁻¹)로 나온다. 기대값은 0.864665(1 − e⁻²).
- 수정(`sensors/sensor_model.py`, `drum_level_dp.py` 레이더 지연): 직전 필터 갱신 뒤 실제 경과시간을
  쓴다. 첫 샘플은 초기화. 미샘플 구간, 반복 호출, 결측 후 복귀에서 시간이 빠지거나 중복되지 않는다.
- 결과: 0.864665. 설정 주기와 호출 주기가 같은 경우는 기준과 같다(비회귀).

### F. 평가 사건 정의의 조용한 변경

- 문제: `truth/drum_level`이 없으면 관측 수위로 대체해 기능 저하 사건을 계산했다.
- 수정(`code/reproduce_analysis.py`, `code/_common.py`): 기본값은 모델 내부 수위(`truth`)이며, 없으면
  `KeyError`로 멈춘다. 관측 수위 사건은 `--event-level-source obs`로만 선택되고 보고서에
  `event_definition_changed: true`가 남으며 `all_passed`가 false가 된다. 원자료 경로 오류는
  `raw_input_error`로 실패 처리한다. 물리 범위 검사(수위 m, 압력 bar, 유량 kg/s, 명령 0–1)로 잘못된
  단위와 필수 채널 누락이 성공으로 처리되지 않는다. 블로다운 유량이 원자료에 없으면 일정표 복원값을
  쓰고 그 출처를 보고서에 표시한다.
- 시험: `code/test_analysis.py`의 `test_event_definition_never_falls_back_silently`(truth 누락 시 오류, obs 모드 표시, 잘못된 모드·단위·필수 채널 누락 거부). 재현 스크립트는 A–E를 다루고 F는 이 시험으로 확인한다.

### 제어기·감시기 입력 경계

- 센서 출력에는 설정되지 않은 truth 채널(예: `level_true_internal`)이 그대로 지나가는 구조가 남아 있다.
  평가용 truth 로그 보존에 필요하므로 센서 쪽은 바꾸지 않고, 제어기 경계에서 조건화기가 허용된 4개
  관측 채널만 넘기도록 제한했다.
- 분석 코드에서 감시 점수와 임계값 보정은 관측값과 적용 명령만 쓴다. `truth/drum_level`은 사건 정의,
  `truth/state_feasible`은 모델 적용영역 노출 판정에만 쓴다. 누설 진행도와 미래 사건 시각은 점수나
  임계값에 들어가지 않는다. 평가 경보기는 기록만 만들고 제어기·보호 정지에 되먹임하지 않는다.

## 4. 실행한 시험과 결과

환경: Python 3.12, `requirements-lock.txt`(iapws 1.5.5). 모두 이번 작업에서 새로 실행했다.

| 명령 | 기준 `dfa7332` | 수정 후보 |
|---|---|---|
| `pytest tests/test_fix_candidate_regressions.py` (A·B·C·E·조건화기 28개) | 24 실패, 4 통과(비회귀 항목) | 28 통과 |
| `pytest tests/test_fix_candidate_transfer.py` (D 2개 + obs 결측 통합 1개) | 3 실패 | 3 통과 |
| `pytest tests` (기본 `-m "not slow"`) | 2 실패, 151 통과, 2 생략, 1 제외 | 2 실패, 182 통과, 2 생략, 1 제외 (기존 153 + 신규 31) |
| `python -B code/test_analysis.py` | — | 9 통과(기존 8 + F 1) |
| `python -B code/test_posthoc_policies.py` | — | 10 통과 |
| `python -B code/test_rerun_plan.py` | — | 3 통과 |
| `python -B code/verify_features.py --archived-tables-only --out <tmp>` | — | rc 0 |
| `python -B code/reproduce_analysis.py --archived-tables-only --out <tmp>` | — | rc 0 |

전체 모음의 2개 실패(`test_governance_policy_contracts`의 `scripts/check_dataset_governance.py`,
`test_workspace_structure`의 `blueprint.md`)는 공개 스냅샷에서 제외된 upstream 작업공간 파일
때문이며 새 결함이 아니다. 생략 2개는 외부 FMU 시험, 제외 1개는 slow 24 h 게이트다. 이 숫자는 이번
실행의 결과이며, 과거 기록의 "151 passed"를 재사용한 것이 아니다.

추가 개발 시험(논문 결과 아님): 300 s 짧은 obs 피드백 운전에서 수위 관측 블록 결측을 넣으면 기준
코드는 결측 표본 0개(결측이 1.5 m 정상값으로 바뀜), 급수 명령 최대 0.822였고, 수정 후보는 결측
표본 32개를 결측으로 처리하고 급수 명령 최대 0.676, 보호 정지 없음.

## 5. 원실험 영향 판정

판정: **미확인**. 원실험 코드와 원자료 없이 아래 가능성만 정리한다.

| 결함 | 원실험 경로와의 관계 | 영향 가능성 | 확인 방법 |
|---|---|---|---|
| A | 보충자료는 10 s 유지 후 사용 불가 조건화를 기술한다. NaN이 PID에 도달했는지는 study 코드에 달려 있다 | 낮음–미확인 | study `source_copy/`의 조건화기와 PID |
| B | 수위 dropout_p 0.0003/표본. 결측이 1.5 m `good`으로 바뀌었다면 관측 수위와 상태 점수에 단발 이상값이 들어간다 | 있음–미확인 | 관측 NPZ에서 `drum_level == 1.5` 표본 수 |
| C | dt 2 s와 back-calculation 이득 1에서 포화 시 과보정 | manual 이후 과도와 1200 s 시점 운전점 | study PID 코드와 trace |
| D | 60 s manual→cascade 전환 | 감시 시작 전 과도, 운전점 | study 전환 코드 |
| E | 센서 주기가 2 s가 아니었다면 지연 상수가 달라진다 | 설정에 따라 다름 | 적용 센서 설정 |
| F | R2는 원자료의 `truth/drum_level`을 사용했다고 기록되어 있다 | 보존 R2 표에는 영향 없음 | 원자료 채널 목록 |

보충자료 S2.3의 설정을 일부 반영한 1,200 s 개발 시험(누설 없음, 구동기 지연·속도 미반영)에서
60 s 전환 직후 급수 명령이 기준 0.245, 수정 후보 0.119였고 1,200 s 시점 수위는 0.784 m와 0.764 m,
급수 명령은 0.95와 0.565였다. 즉 수정은 감시 시작 전 과도와 운전점에 영향을 줄 수 있다. 이 시험은
원실험 설정이 아니므로 원실험 결과가 달라진다는 판정이 아니며, 재실험 결과가 기존 R2와 다를 수
있다는 예고로만 쓴다.

## 6. 물리 모델 경계와 한계

검증 없이 "오류 수정"으로 적용하지 않은 항목과 판정:

| 항목 | 판정 |
|---|---|
| Q/h_fg 재차감, 밀도만 변경, 상승관·기포 계수 조정, 경보 시각을 앞당기는 수정 | 적용하지 않음 |
| 급수온도 전파 | ab4 백엔드는 초기 정격 보정에 설정 `T_fw_C`를 쓰지만 동역학은 경계 입력이 없으면 60 °C 고정값을 쓴다. 연구 설정이 60 °C이므로 이번 누설 실험 경로에는 영향 없음. 다른 급수온도는 미검증 경로로 한계에 둔다 |
| 블로다운 시간 참조 | 물리 적분은 절대시간으로 1,800 s 주기 중 처음 60 s를 계산한다. 분석의 블로다운 입력은 원자료에 없으면 t=0 기준 일정표로 복원하고 출처를 표시한다. study 출력 채널 이름은 원자료로 확인해야 한다 |
| 비보상 DP 설치 조건 | 공개 설정은 기준 레그를 둔 보상형 경로다. 비보상 설치는 실험 경로가 아니므로 한계로 둔다 |
| fouling·불완전 연소 | 이번 누설 실험에서 비활성. 미검증 경로로 한계에 둔다 |

## 7. 기존 기록의 사후 정책 분석

`code/posthoc_alarm_policies.py`는 보존된 R2 표만 읽고 `results_posthoc_r2/`에 쓴다. 정책은
P1 기존 C(공통 임계값, 점수 max 후 600 s 지속), P2(공통 임계값, 성분별 600 s 확정 후 OR),
P3(성분별 자체 임계값, 성분별 확정 후 OR)이다.

| 확인 항목 | 결과 |
|---|---|
| E5 최초 경보 P1/P2/P3 | 11,762 / 11,762 / 11,380 s |
| E6 최초 경보 P1/P2/P3 | 11,848 / 11,856 / 11,158 s |
| 나머지 6개 평가 블록 | 세 정책 동일 |
| 탐지 지연 중앙값 | 세 정책 모두 75.9333분 |
| 정상 경보(개발 4개, 평가 8개) | 개발: 네 방법 모두 0. 평가: 상태 1, 나머지 0 |

이 표는 보존 표의 검산이다. 수정 후 엔진이 재현해야 할 목표가 아니다. 정상 기록의 무경보는 OR
정책의 일반적인 오경보율 보장이 아니며, 40,804개 시점은 독립 실험이 아니다. 반복 경보와 통합
cooldown은 검증하지 않았으므로 최초 경보 분석으로 범위를 둔다. 정의와 단위는
[definitions_and_units.json](../../results_posthoc_r2/definitions_and_units.json)에 있다.

## 8. 보존 상태

`results/`, `results_archived/`, `figures/`, `data/`, `manuscript_verification/`, 기존
`references/pub053_references.json`과 인용 매핑, 릴리스 태그는 바꾸지 않았다. 새 출력은
`results_posthoc_r2/`, `docs/fix_candidate/`, `rerun/`에 있다.

## 9. 남은 입력

1. `observable_baseline_study_20260915T215200Z_be142b32.zip`: study `source_copy/`와 적용 설정.
   수정 후보와 비교해 중복 패치 여부를 판정해야 한다.
2. `PUB053_Manuscript_Package_R2.zip`의 원본 `data/block_design.json`(부하·센서·고장 stream ID).
3. 관측 NPZ 24개와 trace NPZ 24개(`data/episode_metadata.csv` 경로). B의 영향 확인과 원자료 경로
   재분석에 필요하다.
4. 압력·수위 보호 한계와 부하 테이프(적용 설정).
