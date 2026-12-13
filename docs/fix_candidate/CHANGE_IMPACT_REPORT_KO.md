[Home](../../README.md) · [Documentation](../README.md) · [재실험 안내](../../rerun/RERUN_GUIDE_KO.md)

# 재실험 전 수정 후보: 변경·영향 보고서

> **2026-12-13 추가.** 이 수정 엔진으로 설정을 재구성한 새 24개 운전 실험을 실행했다
> ([결과](../../results_reconstructed/README.md)). 그 결과는 원실험에 대한 수정의 영향을 확인한 것이 아니다.
> 설정 재구성, 새 부하·난수, 분석 정의 변경이 함께 작용하므로 아래의 "원실험 영향 미확인" 판단은 그대로다.
>
> **읽는 법.** 아래 상태 표의 "미실행", "후보본 화면 미확인" 같은 판정은 PR #1 작성 시점(2026-12-11)의 기록이며,
> 이력을 남기려고 고치지 않았다. 그 뒤에 바뀐 점은 두 가지다. 첫째, 위의 재구성 설정 신규 실험 24개 운전을
> 실행했다(원실험의 정확한 재현은 여전히 실행할 수 없다). 둘째, 그 실험의 원시 로그 72개를 R2와 별도인 브랜치
> `data/recon24_20261213`에 공개했다. "원실험 영향 확인: 미확인"은 지금도 그대로다.

이 문서는 브랜치 `claude/boilerlens-fix-candidate`(PR #1)의 **재실험 전 수정 후보**를 한 곳에 정리한다.
검토 기준 커밋은 `dfa7332254696c0629d05bf4f8cc016521977e9b`, 보존 연구 릴리스는
`v1.0.6-pub053-r2`다. 1차 수정 후보는 `60c7b15`, 2차 보완은 `7fde337`, 3차 보완은 `830f938`이고, 이 문서는
4차 검토 지적(§4.6)을 반영한 같은 PR의 다음 커밋까지 다룬다. 이 브랜치는 논문용 24개 운전을 실행하지 않았고, `results/`의
**보존된 R2 결과**를 바꾸지 않았다.

## 1. 상태 요약 (2026-12-11 작성 시점)

| 항목 | 상태 | 근거 |
|---|---|---|
| 코드 수정 검증 | **완료(공개 코드와 이번 회귀시험 범위)** | 결함 A–F, 2차 지적(조건화 관측 경로, 오래된 표본 유지, 케스케이드 전환, strict 스키마), 3차 지적(누설 진행도 보호 작동, 유효 노출 구간, 준비 판정과 실행 입력 연결), 4차 지적(종료 시각 동률, 병합된 센서 설정 검사·출처, 보호 범위 설명)을 수정 전 반례와 수정 후 시험으로 확인. study 실행본에 대한 검증은 아님. §3, §4, §6 |
| 실행 경로 검증 | **완료(짧은 개발 운전과 합성 입력 시험)** | 계획 → 엔진 설정 → 운전 → 파일 → 후속 분석을 실제 엔진으로 실행. 부하 테이프·stream ID·센서표가 설정에 들어가는 경로는 합성 입력으로만 시험했다(실제 연구 입력은 없음). 운전시간과 누설 시점을 줄인 설정 재구성 개발 운전이며 연구 결과가 아니다. §5 |
| 원실험 영향 확인 | **미확인** | 원실험 study `source_copy/`, 적용 설정, 원본 `block_design.json`, 관측·trace NPZ 48개를 검토 시점(2026-12-11)에 얻지 못함. §7 |
| 전체 연구 운전 실행 | **미실행** | 실행 가능 판정 실패(원자료 미확보, 보호 한계·stream ID·부하 테이프·study 엔진 파일 없음, 센서표가 기계 판독 형식이 아님, 센서 주기 가정). 실행기는 이 상태에서 study 운전을 거부한다. [재실험 안내](../../rerun/RERUN_GUIDE_KO.md) |
| 웹페이지 | **게시본과 후보본 구분, 후보본 화면 미확인** | 현재 게시된 페이지(https://captw.github.io/boilerlens/)는 `main` 판으로, 2026-12-11 텍스트 확인에서 "Warning lead" 59.0 min을 주 수치로 보여 주고 수정 후보 블록이 없다. PR 후보본 `docs/index.html`은 탐지 지연 75.9 min을 기본 표시로 바꿨다. 후보본은 HTML과 `site.js`의 수치·기본 버튼 상태가 서로 맞는지만 정적으로 확인했고, 데스크톱·모바일 결과 차트와 재현 탭의 실제 화면은 브라우저로 보지 못해 **미확인**이다 |

공개 `simulator_source/`는 원실험 실행본이 아니다. 공개 기본값은 dt 1 s, truth feedback,
3,600 s이고, 연구 기록은 dt 2 s, obs feedback, 21,600 s다. 따라서 아래 재현 수치는 공개
코드의 동작에 대한 것이며, 원실험에 대한 영향은 §7에서 따로 판정한다.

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
  이 정책은 코드에 명시한 제어 동작일 뿐 인증된 안전 정지 정책이 아니다. 유지 시간을 표본 나이로
  계산하도록 2차 보완에서 바꿨다(§4.2).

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
  사건 로그에 남긴다. 입력이 결측이면 추적하지 않고 기록한다. 1차 후보의 clamp 처리와 결측 처리에는
  남은 문제가 있어 2차 보완에서 다시 고쳤다(§4.3).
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

- 센서 출력에는 설정되지 않은 truth 채널(예: `level_true_internal`, `obs/m_leak`)이 그대로 지나가는 구조가
  남아 있다. 평가용 truth 로그 보존에 필요하므로 센서 쪽은 바꾸지 않고, 제어기와 감시기 경계에서
  조건화기가 허용된 4개 관측 채널만 넘기도록 제한했다. 각 행에 채널별 센서 설정 여부
  (`meta/obs_sensor_configured_*`)를 기록하고, 실행기는 센서 설정이 없는 제어 채널을 거부한다(§4.1, §5).
- 분석 코드에서 감시 점수와 임계값 보정은 조건화된 관측값과 적용 명령만 쓴다. `truth/drum_level`은 사건 정의,
  `truth/state_feasible`은 모델 적용영역 노출 판정에만 쓴다. 누설 진행도와 미래 사건 시각은 점수나
  임계값에 들어가지 않는다. 평가 경보기는 기록만 만들고 제어기·보호 정지에 되먹임하지 않는다.

## 4. 2차 검토 지적과 보완

독립 검토가 1차 후보 `60c7b15`에서 지적한 내용을 같은 재현 스크립트로 1차 후보와 현재 코드에 각각
실행했다: `PYTHONPATH=<tree>/simulator_source/src python -B code/dev_checks/repro_review_findings.py --label <name> --out <json>`.
결과는 [repro_review_60c7b15.json](repro_review_60c7b15.json)과 [repro_review_head.json](repro_review_head.json)이다.
모두 개발 시험이며 논문 결과가 아니다.

| 지적 | 1차 후보 `60c7b15` | 현재 코드 |
|---|---|---|
| 조건화된 관측이 로그·분석에 남는가 | 조건화 열 0개 | 8개(`meta/obs_held_*`, `meta/obs_available_*`) + 품질·표본시각·마지막 유효시각·상태·센서 설정 여부 |
| 4 s 주기 센서, 2 s 호출, 결측 뒤 오래된 표본 재전달 | 32 s에도 사용 가능(오래된 표본이 유지 시간을 갱신) | 12 s에 사용 불가(마지막 새 유효 표본 0 s, 10 s 초과) |
| 전환 시 급수유량 1.1 kg/s(외부 출력 상한 초과) | 급수 명령 0.5350, 유량 PID 출력 0.572 | 0.5058, 0.512(적분 한 단계만큼) |
| 전환 시 급수유량 2.0 kg/s | 0.4264, 0.3488 | 0.4877, 0.4748 |
| 전환 순간 수위 NaN | 수위 적분 0.008 → 0.0(오차 0으로 추적) | 0.024 유지, 전환 보류 후 64 s 완료 |
| strict 스키마 20 s 운전(전환 포함) | 0 s에 실패(`level_transfer_output_clamped` 미등록) | 통과, 11행 |

### 4.1 조건화된 관측: 센서 → 제어 → 로그 → 분석

- 정의(`pipeline/step_loop.py` 주석과 같다): 감시기 입력은 시각 t의 관측을 t에서 조건화한 값
  `meta/obs_held_<ch>`와 `meta/obs_available_<ch>`(인과적). 제어기 입력은 직전 단계 관측 obs(t−dt)를 t에서
  조건화한 값 `meta/control_input_<ch>`, `meta/control_input_status_<ch>`이며 시각은 `meta/control_input_obs_time_s`.
  두 경로는 같은 정책을 쓰는 별도 조건화기다. 정렬 규칙은 매 행 `meta/obs_alignment`에도 기록한다.
- 행마다 원시값(`obs/<ch>`), 품질, 표본 시각, 마지막 유효 시각, 상태(valid/held/unavailable), 사용 가능
  여부, 센서 설정 여부를 남긴다. 사용 불가로 바뀌거나 회복될 때 `control_input_<ch>_<status>_t=` 사건을 남긴다.
- 분석: `extract_observation_channels(..., require_conditioned=True)`는 조건화 열이 없으면 `KeyError`로
  멈추고 원시 관측으로 대체하지 않는다. 사용 불가 행은 점수가 NaN, `available=False`이며 지속조건을 끊는다.
  R2 경로는 보존 자료를 위해 기본값 `False`를 유지하고, 어떤 입력을 썼는지 `observation_source`로 보고한다.
- 누설 진행도, 누설 유량, 미래 사건 시각은 플랜트 모형 입력일 뿐 제어기·감시기 입력에 들어가지 않는다.
- 시험: 실제 엔진 → 저장 파일 → 분석 경로에서 단일 결측(30 s 유지), 10 s 초과 결측(58 s까지 유지, 60 s 사용
  불가, 66 s 회복), 유한하지만 품질 불량 값(9.9 m를 쓰지 않고 유지), 회복을 확인하고, 사용 불가 행이 지속조건을
  끊어 경보 시각이 60 s에서 86 s로 바뀌는 것을 확인한다(`code/test_followup_analysis.py`).

### 4.2 오래된 표본이 유지 시간을 갱신하던 문제

- 문제: 조건화기가 호출 시각을 마지막 유효 시각으로 썼다. 센서가 새 표본을 만들지 않은 호출에서 이전
  표본이 다시 전달되면 유지 시간이 계속 늘어났다.
- 수정(`sensors/sensor_model.py`, `sensors/conditioner.py`): 센서가 채널별 표본 시각과 새 표본 여부를
  알려 주고(`last_sample_info()`), 조건화기는 새 유효 표본(유한값, 품질 good/degraded)만 받아들여 마지막 유효
  시각을 **표본 시각**으로 둔다. 유지 가능 여부는 표본 나이 ≤ 10 s로 판정한다. DP 파생 채널은 수위 표본의
  시각을 따른다.
- 시험(`tests/test_fix_candidate_review2.py`): 센서+조건화기 결합에서 4 s 주기·2 s 호출, 같은 주기(나이 0),
  느린 센서의 정상 재전달, 결측 뒤 회복, 유한 불량값 거부.

### 4.3 케스케이드 전환과 무효 입력 정책

- 문제 1: 외부 수위 PI 출력이 상한을 넘을 때 clamp 전 값으로 내부 유량 설정을 계산해 유량 PI 초기화가
  실제 설정과 맞지 않았고, 전환 직후 명령이 크게 움직였다.
- 수정 1(`control/three_element.py`): 외부 출력을 PI 한계로 clamp한 **실제 가능한 출력**으로 수위 PI를
  `track(출력, error=수위 오차)`로 초기화하고, 그 출력으로 계산한 유량 설정과 남은 유량 오차로 유량 PI를
  `track(밸브 위치, error=유량 설정 − 급수유량)`으로 초기화한다. 다음 단계 변화는 적분 한 단계(ki·e·dt)로
  제한되고 비례항 도약(kp·e)이 생기지 않는다. clamp 사건은 `level_transfer_output_clamped_t=`.
- 문제 2: 전환 순간 수위가 NaN이면 오차 0으로 추적해 적분 상태를 지웠다.
- 수정 2: 입력이 무효이면 전환을 **보류**한다(`level_transfer_deferred_invalid_input_t=`). 보류 중에는 수위·유량
  PI 상태를 보존하고 급수 밸브를 현재 위치에 유지하며 내부 유량 루프도 갱신하지 않는다. 유효 입력이 돌아오면
  그 시점 값으로 위 초기화를 하고 `level_transfer_completed_t=`를 남긴다. 압력 루프도 같은 방식
  (`pressure_transfer_*`). manual로 들어갈 때는 추적하지 않고, manual에서 나올 때 초기화한다.
- 정상 케스케이드 운전 중 수위 입력이 만료(사용 불가)된 경우는 전환 보류와 다르다. 코드
  (`control/three_element.py`, `control/pid.py`)는 수위 PI에 NaN 오차가 들어오면 상태를 보존하고 **마지막 외부 출력을
  유지**한다. 내부 유량 PI는 유지된 외부 출력과 현재 증기유량으로 유량 설정을 만들고, 증기유량과 급수유량 입력이
  유효하면 **계속 갱신**한다. 유량 입력도 무효이면 유량 PI도 마지막 출력을 유지한다. 반면 전환 보류 중에는 수위·유량
  PI 상태를 둘 다 건드리지 않고 급수 밸브 목표를 현재 위치에 고정한다. 2차 보고서의 "유량 설정을 새로 만들지 않고
  밸브를 유지한다"는 서술은 전환 보류에만 맞고 정상 운전 중 만료에는 맞지 않아 고쳤다. 제어 코드는 바꾸지 않았다.
  둘 다 명시적 제어 동작이며 인증된 안전 정책이 아니다.
- 시험: 급수유량 1.1·1.4·2.0 kg/s에서 전환 후 변화가 적분 한 단계 이내, NaN 수위 전환 보류·적분 보존·밸브
  유지·회복 후 완료.

### 4.4 strict 스키마

- 새 사건을 `schema.py`의 사건 문법에 등록했다: `control_input_*_{valid,held,unavailable}_t=*`,
  `*_transfer_output_clamped_t=*`, `*_transfer_deferred_invalid_input_t=*`, `*_transfer_completed_t=*`, 구동기
  `*_actuator_hold_invalid_command`. 모든 사건을 허용하는 방식은 쓰지 않았고 strict 검사는 그대로다.
  스키마 버전 문자열(v1.1.1)은 기존 시험·설정이 고정하고 있어 바꾸지 않았다.
- 시험: strict 모드 40 s 운전에서 manual→cascade 전환, 수위 결측 10–30 s(유지 → 만료 → 회복), 제어 입력
  한 단계 지연을 확인한다(`test_strict_schema_run_with_transfer_dropout_expiry_and_recovery`). 재현 스크립트의
  20 s strict 운전도 통과한다.

### 4.5 3차 검토 지적과 보완

재현 스크립트는 수정 전 코드(`7fde337` 작업트리)와 현재 코드에 같은 입력으로 실행했다. 모두 공개 코드의 짧은 개발
시험이며 원실험 재현이 아니다.

**(1) 누설 진행도 보호가 연구 운전 명령에 작용하던 문제.** 원인: 고장 스케줄러가 누설 진행도(0.7 경보, 1.0 정지)를
안전 상태로 내보냈고, 이 상태가 `_apply_safety_interlocks`로 연료·급수 명령을 0으로 만들었다. 진행도는 누설 일정에서
나온 값이라 공정이 실제로 한계에 닿았는지와 무관하다.

| 경우 (D1 누설, 16 s, 시작 2 s, 진행 4 s, k 1e-6) | 수정 전 | 수정 후 |
|---|---|---|
| 진행 완료, 공정 한계 미도달 | t=6 s 정지, `trip_faults=["tube_leak"]`, 연료·급수 명령 0 | 정지 없음, 상태 safe. t=6 s 수위 0.8232 m, 압력 7.0156 bar, 누설 2.45e-6 kg/s, 연료 명령 0.66, 급수 명령 0.03 유지 |
| 압력 정지 한계를 5.0 bar로 낮춘 대조 | t=0 s 정지(`pressure_H`) | 같음: t=0 s 정지, 명령 0 |

수정: 스케줄러에 `progress_actuation` 선택을 두고, 실행기는 `safety.fault_progress_actuation: false`로 설정한다. 이때 진행
경보·정지는 `tube_leak_progress_alarm_t=`, `tube_leak_progress_trip_t=` 사건과 `meta/fault_progress_*_count` 열로
기록만 되고 구동기 명령에는 작용하지 않는다. 기존 공정 보호와 제어기·센서 상태 관련 보호(`ProcessSafetyMonitor`: 수위·압력 한계, 급수 저유량, 제어기 포화 시간 초과, 센서 품질 불량 경보)는 그대로 유지한다(보호 논리는 바꾸지 않았다). 엔진 기본값은
바꾸지 않아(진행도 작용 유지) 기존 시험과 기존 설정의 동작은 같다. 2차 보고서 §5의 개발 운전 설명을 바로잡았다(§5).
시험: `tests/test_fix_candidate_review3.py` 3개, `code/test_rerun_runner.py`의 보호 2개.

**(2) 유효 노출 구간을 후속 분석 전체에 적용.** 원인: 노출 끝(운전 종료·보호 정지·적용영역 이탈 중 가장 이른 시각)을
첫 경보 판정에만 쓰고, 특징 재구성·개발 정상 기준 적합·임계값·정상 경보 수·노출시간·기능 사건에는 쓰지 않았다.

| 반례 (합성 기록, `code/dev_checks/repro_review3_interval.py`) | 수정 전 | 수정 후 |
|---|---|---|
| A: 개발 정상 운전이 200 s에 적용영역 이탈, 400 s 뒤 명령 변경 | σ_D 0.000587 → 0.1423으로 변해 임계값(θ_D 2.479 → 1.418)과 평가 판정이 바뀜. 누설 D 160 s 탐지 → 적용영역 이탈 중도절단 | 이탈 뒤 자료를 바꿔도 σ_D 0.000525, 임계값, 판정(D 160 s 탐지)이 같음 |
| B: 시작 60 s, 보호 정지 200 s, 기록 1,200 s | 노출 1,140 s, 정지 뒤 표본까지 경보 11개 | 노출 140 s, 경보 수가 정지 뒤 자료와 무관(1개) |
| C: 경보 204 s, 적용영역 이탈 280 s, 사건 300/420 s | 사건 관측으로 처리, 선행시간 계산 | 사건 미관측(`event_not_observed`), 선행시간 없음 |

수정(`code/followup_analysis.py`): 모든 episode의 노출 끝을 특징 재구성 전에 계산하고 기록을 그 시각에서 자른 뒤 재구성·
적합·임계값·정상 경보 수·노출시간·감시 전 경보 수를 계산한다. 경계 규칙: 보호 정지·적용영역 이탈 시각의 행은 제외(t <
끝), 운전 종료이면 마지막 행 포함. 개발 정상 표본이 감시 가능 행 10개 미만이면 `InsufficientDevelopmentData`로 명시적으로
멈춘다. 기능 사건은 120 s 지속 전체가 구간 안에서 확인될 때만 관측으로 보고, 구간 밖이나 확인 전에 끝나면 선행시간을
내지 않는다. 탐지 지연은 사건과 무관하게 첫 경보로 계산하고, 사건 뒤 경보는 음수 선행시간, 미탐지·중도절단 수를 유지한다.
R2 재현 경로(`_common.py`)는 바꾸지 않았다. 시험: `code/test_followup_analysis.py` 17개(새 6개: 반례 A·B·C, 전체 경계
불변성, 경계 행 규칙, 개발 자료 부족).

**(3) 준비 판정과 실제 실행 입력의 연결.** 원인: `load_realization`과 `study_engine_patches`는 경로 문자열과 해시 길이만
봤고, 실행기는 부하 테이프·stream ID·센서표를 읽지 않고 공개 load-follow 부하, plant 시드 재사용, 가정 급수 센서를 썼다.

| 반례 (`code/dev_checks/repro_review3_inputs.py`) | 수정 전 | 수정 후 |
|---|---|---|
| 없는 파일 + 해시 `"z"*64` | 두 설정 모두 실패 항목 없음 | "sha256 is not 64 lower-case hex digits", 형식이 맞으면 "not found" |
| 유효한 부하 테이프·stream ID·센서표 입력 | 엔진 설정 해시 그대로(load_follow, 센서 시드 없음, 가정 급수 센서) | 설정 변경: `scenario.type: tape`, `sim.sensor_seed` 적용, 네 제어 채널 센서값이 표와 같음 |

수정: 형식을 정했다(`code/rerun_study.py` 주석, `rerun/rerun_plan.json` note). 부하 테이프는 파일 존재, SHA-256 형식과 내용
해시, 시간축(0 s부터 운전시간 이상, 순증가), 값(0–1)을 확인하고 실행기가 `scenario.type: tape`로 적용한다. stream ID는
정수 시드만 받는다. 부하 ID는 테이프가 없을 때 부하 시드로, 센서 ID는 `sim.sensor_seed`로 쓰고 고장 ID는 누설 법칙에 난수가
없어 기록만 한다. 이 정수 시드가 원 생성기 상태와 같은지는 확인할 수 없다. 센서표는 네 제어 채널의 수치 사전이어야
하며, 현재 계획의 문서명 문자열은 실행 불가로 판정된다. study 엔진 파일은 존재·해시를 확인하고 후보 엔진의 대응 파일과
바이트 단위로 비교해 다르면 실행 불가로 두며 자동으로 덮어쓰지 않는다. study 프로필은 모든 파일이 같을 때만 실행하고
`run_manifest.json`에 엔진 파일별 해시를 남긴다. 쌍 운전은 "같은 시드"가 아니라 같은 물리 시간의 외생 입력을 비교한다:
시간 격자, 부하 명령, 센서 난수 추출 전체의 개수와 해시가 같아야 하고 다르면 실행을 멈춘다. 시험: `code/test_rerun_plan.py`
23개(새 6개), `code/test_rerun_runner.py` 9개(입력 반영 7, 보호 2). 엔진 쪽에는 `sim.sensor_seed`와 `scenario.type: tape`를
추가했고 지정하지 않으면 기존 동작과 같다.

### 4.6 4차 검토 지적과 보완

재현 스크립트는 수정 전 코드(`830f938` 작업트리)와 현재 코드에 같은 입력으로 실행했다. 합성 기록·합성 계획과 20 s 엔진
운전만 쓴 개발 시험이며 원실험 재현이 아니다. 물리식, PI 이득, 검출 정책, 임계값 선정 규칙, 보호 논리는 바꾸지 않았다.

**(1) 종료 시각이 같을 때의 우선순위.** 원인: `exposure_bounds()`와 `block_outcome()`이 같은 시각이면 운전 종료를
보호 정지·적용영역 이탈보다 먼저 골랐다. 그래서 첫 정지나 이탈이 마지막 기록 시각에 생기면 그 행이 유효 구간에 들어가고,
그 행에서 끝나는 경보와 사건 확인이 인정됐다.

| 반례 (`code/dev_checks/repro_review4_tie.py`, 2 s 간격, 마지막 행 1,200 s, 누설 시작 150 s, 사건 조건 1,080 s부터) | 수정 전 | 수정 후 |
|---|---|---|
| 1,200 s에 첫 보호 정지 | 끝 사유 run_end, 601행 유지. 일곱 감시기·정책 모두 사건 관측(확인 1,200 s), 선행시간 −10 s(S, F)·920 s(나머지) | 끝 사유 protection_trip, 600행 유지(마지막 유효 행 1,198 s). 모두 `event_unconfirmed_at_exposure_end`, 선행시간 없음. 탐지 지연 940 s·10 s는 그대로 |
| 1,200 s에 첫 적용영역 이탈 | 위와 같음(run_end, 사건 관측, 선행시간 계산) | 끝 사유 domain_exit, 600행, 사건 미확정, 선행시간 없음 |
| 정지·이탈 시각과 같은 1,200 s 경보 (`block_outcome`) | detected, 첫 경보 1,200 s | censored_protection_trip / censored_domain_exit, 첫 경보 없음 |
| 개발 정상 운전의 마지막(정지) 행만 변경 | 적합값과 임계값이 바뀜(S 3.108→2.882, D 2.567→0.669 등) | 적합값·임계값·블록 결과 모두 같음 |

수정: 끝 시각 선택(`exposure_end`)과 경계 행 판정(`inside_interval`)을 함수 하나씩으로 두고 기록 절단과 블록 판정이 함께
쓴다. 같은 시각이면 보호 정지, 적용영역 이탈, 운전 종료 순이다. 정지·이탈이 없는 정상 종료에서는 마지막 행이 들어간다.
정지·이탈 전의 유효한 경보와 지연은 그대로 둔다. 시험: `code/test_followup_analysis.py`의 `LastRowTie` 7개(마지막 행 정지
제외, 마지막 행 이탈 제외, 같은 행 정지·이탈 순서, 정상 종료 마지막 행 포함, 개발 정상 마지막 무효 행 불변, 마지막 무효 행에서
끝나는 사건 지속 미확정, 정지·이탈 시각 경보 비탐지). 이 중 6개는 `830f938` 코드에서 실패한다(정상 종료 시험은 양쪽 통과).

**(2) 병합된 최종 센서 설정 검사와 출처.** 원인: 준비 검사는 입력 센서표만 검사했고, 실행기는 그 표를 공개 기본 설정에
병합한 뒤 다시 검사하지 않았다. 또 병합된 채널 전체를 표의 상태(confirmed)로 기록해, 기본 설정에서 상속된 값까지 확인값처럼 보였다.

| 반례 (`code/dev_checks/repro_review4_sensor.py`, 완전한 합성 계획의 drum_pressure 항목이 `{"range_min": 30.0}`뿐) | 수정 전 | 수정 후 |
|---|---|---|
| 준비 검사 | 통과 | 실패: "drum_pressure: effective range_min 30.0 (plan:sensor_table) >= range_max 20.0 (ab4_marine_aux.yaml sensors.drum_pressure.range_max, 상속)" |
| 실행기 설정 | 30–20 bar 설정을 엔진에 넘김. 20 s 운전 끝 관측 압력 20.0 bar(실제 7.05 bar), 품질 bad | 엔진 실행 전 같은 메시지로 거부 |
| 출처 기록 | `sensors.drum_pressure` 한 항목, 상태 confirmed(상속값 포함) | 값마다 기록. 표의 값은 표 상태, 표에 없는 샘플 주기는 `sensor_sample_period_s`의 상태, 상속값은 `base_config`(출처 `ab4_marine_aux.yaml sensors.<채널>.<키>`) |

수정: `rerun_study.effective_sensor_config()`가 표를 공개 기본 설정에 병합하고 실제 적용 설정을 검사한다(채널별 설정 존재,
SENSOR_KEYS 값 범위, 샘플 주기, 두 값이 모두 있을 때 range_min < range_max). 준비 검사와 실행기가 같은 함수와 같은 기본 설정
파일(`rerun_study.BASE_CONFIG`)을 쓴다. 표가 없는 개발 운전의 기본 설정도 같은 검사를 거친다. 완전한 유효 표는 전처럼 통과하고
적용된다. 실제 계획의 준비 판정 실패 12개는 `830f938`과 같다. 시험: `code/test_rerun_plan.py` 1개(병합 뒤 거부, 유효한 부분
항목 통과), `code/test_rerun_runner.py` 2개(실행 전 거부, 상속값 출처)와 기존 표 반영 시험의 출처 확인 강화. 세 시험 모두
`830f938`에서 실패한다.

**(3) 보호 범위 설명.** "압력·수위 보호만 작동한다"는 표현은 코드와 맞지 않았다. `ProcessSafetyMonitor`에는 수위·압력
한계 외에 급수 저유량, 제어기 포화 시간 초과, 센서 품질 불량 경보가 있고(센서 품질 불량은 기본 설정에서 경보이며 정지 조건은
아님), 모두 연구 운전에서 그대로 작동한다. 보호 논리는 바꾸지 않고 설명만 고쳤다: 누설 진행도 임계값은 기록만 하며 구동기
명령에는 작용하지 않고, 기존 공정 보호와 제어기·센서 상태 관련 보호는 유지한다. 고친 곳: 이 보고서 §4.5·§5, 재실험 안내,
`docs/KNOWN_LIMITATIONS.md`, 실행기 주석과 출처 문자열, 관련 시험·개발 스크립트 설명, PR 본문. `rerun/rerun_plan.json`의
`protection` 값("idealised process protection on plant truth; ...")은 출처가 보충자료 S2.3으로 기록된 계획 값이라 이번에 바꾸지
않았다. 이 값은 제어기 포화와 센서 품질 경보가 truth가 아닌 제어기·센서 상태를 쓴다는 점을 담지 못하며, 보충자료 원문과의
대조는 이번에 다시 하지 않았다.

## 5. 재실험 실행 경로

| 구성 | 내용 |
|---|---|
| `code/rerun_runner.py` | 하나의 계획(`rerun/rerun_plan.json`)과 episode overlay → 엔진 설정 → 블록별 정상·누설 쌍 운전 → `rerun_outputs/` 파일. 설정값마다 상태(confirmed/documented/assumed/base_config/dev_override/not_used)를 `<episode>.provenance.json`에 남긴다. 누설 진행도 임계값은 기록만 하며 구동기 명령에는 작용하지 않는다. 기존 공정 보호와 제어기·센서 상태 관련 보호는 유지한다. 계획에 기계 판독 형식의 부하 테이프·stream ID·센서표가 있으면 검사 후 적용하고, 없으면 가정 값을 쓰고 provenance에 assumed로 남긴다. 센서표는 공개 기본 설정에 병합한 실제 설정을 준비 검사와 같은 함수로 엔진 실행 전에 검사하고, 상속값은 base_config로 기록한다. 같은 블록의 두 운전은 시간 격자, 부하 명령, 센서 난수 추출 전체가 같은지 확인하고 다르면 멈춘다. `run_manifest.json`에 코드 커밋·작업트리 상태, 엔진·분석 코드 해시, 엔진 파일별 해시, 계획 해시, 재정의 값, 파일 해시를 쓴다. 경보는 운전 중 계산하지 않는다(기록 전용). 보존 디렉터리에는 쓰지 않는다 |
| `code/followup_analysis.py` | 후속 실험 분석 정의(결함 수정이 아닌 분석 정의 변경). 노출 끝(운전 종료·보호 정지·적용영역 이탈 중 가장 이른 시각)을 먼저 계산해 모든 기록을 자른 뒤 특징 재구성·기준 적합·임계값·정상 경보를 계산한다. 주 지연 = 누설 시작 이후 노출 끝까지의 첫 확정 경보 − 누설 시작. 미래 사건으로 경보를 제외하지 않으며 사건 뒤 경보는 음수 선행시간. 미탐지·보호 정지 중도절단·적용영역 이탈 중도절단을 사유와 함께 기록. 경보 시각 행의 누설 유량·증기 유량·비·압력. P1·P2·P3의 임계값과 조합 순서를 따로 기록. 정상 경보는 개발·평가 분리 |
| `code/rerun_study.py` | 문서 목록 점검과 실행 가능 판정 분리(재실험 안내 §3) |

개발 운전(설정 재구성, 연구 결과 아님):

```bash
python -B code/rerun_runner.py --profile dev --blocks D1,E1 --horizon-s 600 \
    --onset-s 200 --progression-s 300 --out rerun_outputs/dev/smoke3
python -B code/followup_analysis.py --runs rerun_outputs/dev/smoke3 --out rerun_outputs/dev/smoke3/analysis \
    --start-s 120 --window-s 60 --persist-s 60 --renotify-s 180
```

2차 개발 운전(`7fde337`, `rerun_outputs/dev/smoke`)의 설명 정정: 두 누설 운전의 500 s 정지는 공정 보호가 아니었다.
500 s는 누설 시작 200 s + 진행 300 s로 진행도가 1.0이 된 시각이고, 그 행의 `trip_faults`는 `["tube_leak"]`, 압력
6.995 bar와 수위 0.732 m는 공정 정지 한계 안이었다. 즉 누설 진행도 정지가 명령을 0으로 만들었다. 2차 보고서의
"보호 정지" 중도절단 결과(D1 전부 `censored_protection_trip` 등)는 이 결함의 산물이므로 쓰지 않는다.

3차 수정 후 같은 명령으로 다시 실행(`rerun_outputs/dev/smoke3`, 2026-12-11): 4개 운전(각 301행)이 약 41 s에 끝났다.
두 블록 모두 시간 격자·부하 명령·센서 난수 추출 3,611개가 정상·누설 운전에서 같았다. 누설 운전에 정지가 없었고
진행도 정지는 기록 열에만 1회 남았다. 기본 설정의 공정 경보가 정상·누설 운전 모두 같은 시각에 한 표본씩 있었다
(D1 218 s, E1 158 s, 명령 상한 0.95 아래). 후속 분석에서 모든 운전의 노출 끝은 운전 종료(600 s)였다. 평가 블록 E1은
D·P3가 414 s(지연 214 s), C·P1·P2가 432 s(지연 232 s)에 탐지했고 F·S는 미탐지였다. 개발 블록 D1은 S만 570 s에
탐지했다. 정상 경보는 평가 정상 운전에서 D 2회, C·P1 1회였다. 운전시간, 누설 시점, 창 길이를 모두 줄였고 센서표·부하
테이프는 가정 값이므로 이 숫자로 감시기를 비교하지 않는다. 출력은 `.gitignore`의 `rerun_outputs/`에 있어 커밋하지 않았다.

## 6. 실행한 시험과 결과

환경: Python 3.12, `requirements-lock.txt`(iapws 1.5.5). 아래 표의 결과는 모두 4차 보완 코드에서 2026-12-12에 새로
실행한 것이다(3차 결과는 2026-12-11 `830f938` 기준이었다). 단, "3차 지적 재현" 줄과 기준 코드(`dfa7332`, `60c7b15`)
쪽 재현 기록은 이번에 다시 돌리지 않은 이전 기록이다.
시뮬레이터 시험은 `cd simulator_source && PYTHONPATH=src python -B -m pytest -q <대상>`, 분석 시험은 저장소
루트에서 `PYTHONPATH=simulator_source/src python -B code/<시험>.py`로 실행했다.

| 구분 | 명령 | 결과 |
|---|---|---|
| 핵심 회귀(1차) | `tests/test_fix_candidate_regressions.py tests/test_fix_candidate_transfer.py` | 통과(전체 모음에 포함) |
| 2차 검토 회귀·strict 통합 | `tests/test_fix_candidate_review2.py` (표본 유지 5, 전환 3, 무효 입력 전환 1, strict 40 s 1) | 10 통과 |
| 3차 검토 회귀(진행도 보호) | `tests/test_fix_candidate_review3.py` (기본값 유지, 진행도 기록 전용, 공정 한계 정지) | 3 통과 (`review2`와 함께 13 통과) |
| 시뮬레이터 전체 | `tests` (기본 `-m "not slow"`) | 195 통과, 2 실패, 2 생략, 1 제외 (521 s, 4차 수정 후. 4차에서 엔진 소스는 바꾸지 않음) |
| 로그→후속 분석 | `code/test_followup_analysis.py` (규칙 9, 실제 엔진→파일→분석 2, 유효 노출 구간 6, 종료 시각 동률 7) | 24 통과 |
| 준비 판정 실패 사례 | `code/test_rerun_plan.py` (기존 3, 실패 사례·완전 합성 계획 통과 12, 입력 파일·형식 6, 비공개 경로 2, 병합 뒤 센서 설정 1) | 24 통과 |
| 판정 입력 → 실행 설정 | `code/test_rerun_runner.py` (테이프·해시·운전시간·stream ID·센서표 반영 5, 병합 센서 설정 거부·상속값 출처 2, 짧은 테이프 운전과 쌍 외생 입력 2, 진행도 보호 해제·공정 한계 2) | 11 통과 |
| R2 분석 시험 | `code/test_analysis.py` | 9 통과 |
| 사후 정책 | `code/test_posthoc_policies.py` | 10 통과 |
| R2 보존 | `code/verify_features.py --archived-tables-only`, `code/reproduce_analysis.py --archived-tables-only` | 둘 다 종료 코드 0 |
| R2 보존 | `code/posthoc_alarm_policies.py --out <tmp>`와 `results_posthoc_r2/` 비교 | 바이트 단위로 같음 |
| R2 보존 | `git diff dfa7332 -- results results_archived figures data manuscript_verification` | 변경 없음 |
| 파일 목록 | 깨끗한 clone에서 `code/dev_checks/build_file_manifest.py --check` | PR 본문에 결과 기록 |
| 검토 지적 재현 | `code/dev_checks/repro_review_findings.py` (1차 후보와 현재 코드) | §4 표. 4차 수정 뒤 현재 코드 결과가 [repro_review_head.json](repro_review_head.json)과 같음 |
| 3차 지적 재현 | `code/dev_checks/repro_review3_protection.py`, `repro_review3_interval.py --code <dir>`, `repro_review3_inputs.py --code <dir>` (`7fde337`과 현재 코드) | §4.5 표 (2026-12-11 실행) |
| 4차 지적 재현 | `code/dev_checks/repro_review4_tie.py --code <dir>`, `repro_review4_sensor.py --code <dir>` (`830f938`과 현재 코드) | §4.6 표 |
| 실제 계획 준비 판정 | `code/rerun_study.py` | 미완료, 실패 12개(`830f938`과 같은 목록) |
| 결함 A–E 재현 | `code/dev_checks/repro_defects_a_to_f.py --src simulator_source/src --json <out>` | 현재 코드 결과가 [repro_fix_candidate.json](repro_fix_candidate.json)과 같음 |

**비회귀와 upstream 실패의 구분.** 전체 모음의 2개 실패(`test_governance_policy_contracts`의
`scripts/check_dataset_governance.py`, `test_workspace_structure`의 `blueprint.md`)는 공개 스냅샷에서 제외된
upstream 작업공간 파일 때문이며 기준 `dfa7332`에서도 같은 2개가 실패한다(이전 실행: 151 통과. 기준 코드 실행은 이전 기록이다). 생략 2개는
외부 FMU 시험, 제외 1개는 slow 24 h 게이트다. 통과 수 195는 기존 153과 수정 후보 시험 42개(1차 29, 2차 10, 3차 3)의 합이다. 2개 실패는 이번에 새로 생긴 실패가
아니라 위 upstream 파일 부재 때문이며, 새 시험의 실패는 없다. 1차 후보에서 수정 전·후가 같아야 하는 비회귀 항목(정상 DP 측정, 설정 주기와 호출 주기가 같은 필터
등)도 이 모음에 들어 있다.

**기준 코드에서의 증거.** 1차 보고서의 "새 회귀시험이 기준 코드에서 다수 실패"라는 집계는 근거로 쓰지
않는다. 기준 `dfa7332`에서 새 시험 파일은 수정 후보에만 있는 이름(예: `INVALID_INPUT_POLICY`)을 가져오다
**수집 단계 ImportError**로 멈추므로, 실패 수는 결함을 보여 주지 않는다. 대신 결함별 증거는 공개 진입점만 쓰는
재현 스크립트를 기준 코드와 수정 코드에 각각 실행한 기록이다: A–E는
[repro_baseline_dfa7332.json](repro_baseline_dfa7332.json) 대 [repro_fix_candidate.json](repro_fix_candidate.json),
2차 지적은 [repro_review_60c7b15.json](repro_review_60c7b15.json) 대 [repro_review_head.json](repro_review_head.json).
F는 기준 코드의 분석 경로 동작(관측 수위로 조용히 대체)을 `code/test_analysis.py`의 시험으로 고정했다.

추가 개발 시험(논문 결과 아님): 300 s 짧은 obs 피드백 운전에서 수위 관측 블록 결측을 넣으면 기준
코드는 결측 표본 0개(결측이 1.5 m 정상값으로 바뀜), 급수 명령 최대 0.822였고, 1차 수정 후보는 결측
표본 32개를 결측으로 처리하고 급수 명령 최대 0.676, 보호 정지 없음.

## 7. 원실험 영향 판정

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

## 8. 물리 모델 경계와 한계

검증 없이 "오류 수정"으로 적용하지 않은 항목과 판정:

| 항목 | 판정 |
|---|---|
| Q/h_fg 재차감, 밀도만 변경, 상승관·기포 계수 조정, 경보 시각을 앞당기는 수정 | 적용하지 않음 |
| 급수온도 전파 | ab4 백엔드는 초기 정격 보정에 설정 `T_fw_C`를 쓰지만 동역학은 경계 입력이 없으면 60 °C 고정값을 쓴다. 연구 설정이 60 °C이므로 이번 누설 실험 경로에는 영향 없음. 다른 급수온도는 미검증 경로로 한계에 둔다 |
| 블로다운 시간 참조 | 물리 적분은 절대시간으로 1,800 s 주기 중 처음 60 s를 계산한다. 분석의 블로다운 입력은 원자료에 없으면 t=0 기준 일정표로 복원하고 출처를 표시한다. study 출력 채널 이름은 원자료로 확인해야 한다 |
| 비보상 DP 설치 조건 | 공개 설정은 기준 레그를 둔 보상형 경로다. 비보상 설치는 실험 경로가 아니므로 한계로 둔다 |
| fouling·불완전 연소 | 이번 누설 실험에서 비활성. 미검증 경로로 한계에 둔다 |

## 9. 기존 기록의 사후 정책 분석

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

## 10. 보존 상태

`results/`, `results_archived/`, `figures/`, `data/`, `manuscript_verification/`, 기존
`references/pub053_references.json`과 인용 매핑, 릴리스 태그는 바꾸지 않았다(`git diff dfa7332 --` 해당
경로 결과 없음). 새 출력은 `results_posthoc_r2/`, `docs/fix_candidate/`, `rerun/`에 있다.

파일 목록: 1차 후보의 `docs/FILE_MANIFEST.*`는 `results_posthoc_r2/`의 CSV 4개를 Windows 줄바꿈(CRLF)
작업본에서 해시해 커밋된 내용(LF)과 달랐다(예: `policy_summary.csv` 663 대 655바이트). 사후 분석 CSV를 LF로
쓰도록 바꿨고(내용은 커밋본과 바이트 단위로 같음), 파일 목록은 이제
`code/dev_checks/build_file_manifest.py --write`가 git 인덱스의 커밋 바이트로 만든다. 깨끗한 clone에서
`--check`로 파일 집합·크기·해시와 Markdown 표가 JSON과 같은지 확인한다(§6).

`private_inputs/`(원실험 자료를 받으면 두는 곳)와 `rerun_outputs/`는 `.gitignore`에 있어 공개 커밋에
들어가지 않는다.

## 11. 남은 입력

1. `observable_baseline_study_20260915T215200Z_be142b32.zip`: study `source_copy/`와 적용 설정.
   수정 후보와 비교해 중복 패치 여부를 판정해야 한다.
2. `PUB053_Manuscript_Package_R2.zip`의 원본 `data/block_design.json`(부하·센서·고장 stream ID).
3. 관측 NPZ 24개와 trace NPZ 24개(`data/episode_metadata.csv` 경로). B의 영향 확인과 원자료 경로
   재분석에 필요하다.
4. 압력·수위 보호 한계와 부하 테이프(적용 설정).
5. 센서 채널별 갱신 주기와 급수유량 센서 설정. 계획의 `sensor_table`이 네 제어 채널의 수치 사전이어야 실행 가능하다
   (지금은 문서명만 있어 실행기는 공개 기본 센서와 증기유량 센서를 본뜬 급수 센서를 가정으로 쓴다).

자료를 받으면 `private_inputs/`에 두고 `rerun_plan.json`에 SHA-256을 기록한 뒤 `rerun_study.py --check`를
다시 실행한다. 판정이 통과해도 그것은 입력이 완전하고 일관적이라는 뜻이며, 원래 출력과 같다는 뜻은 아니다.
