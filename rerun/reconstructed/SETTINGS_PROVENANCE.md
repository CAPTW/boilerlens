# 재구성 설정 실험의 설정 출처표

이 표는 `rerun/reconstructed/plan.json`에서 자동으로 만든 것입니다 (`python -B code/reconstructed_study.py table`).
이 실험은 수정된 BoilerLens 엔진과 명시적으로 재구성한 설정으로 새로 실행한 24개 운전입니다. R2 원실험의 복원이나 원결과의 재현이 아닙니다.

| 출처 등급 | 뜻 | 설정 수 |
|---|---|---|
| 보존 기록 (`preserved_record`) | value read from a preserved machine-readable record in this repository | 8 |
| 원고·보충자료 (`manuscript_supplement`) | value stated in the preserved R2 manuscript or supplement text | 22 |
| 공개 기본 설정 채택 (`public_base_adopted`) | value of the public simulator base config, adopted as this experiment's own setting; not known to equal the original | 4 |
| 이번 실험의 새 선택 (`new_choice`) | value chosen for this experiment, with the rationale given | 4 |

실행마다 엔진 설정의 모든 값과 출처 등급은 실행 디렉터리의 `<episode>.provenance.json`에 있습니다. 계획에 이름이 없는 엔진 값은 공개 기본 설정에서 그대로 상속되며 `public_base_adopted`로 기록됩니다.
메타데이터의 기능 사건·정지·영역 이탈 시각(`functional_start_s`, `functional_confirm_s`, `process_trip_s`, `domain_exit_s`)은 입력으로 쓰지 않습니다.

| 설정 | 출처 등급 | 값 | 출처 | 근거·비고 |
|---|---|---|---|---|
| `dt_s` | 보존 기록 | 2.0 | data/episode_metadata.csv dt_s |  |
| `horizon_s` | 보존 기록 | 21600.0 | data/episode_metadata.csv duration_s |  |
| `controller_sensor_logger_period_s` | 원고·보충자료 | 2.0 | Supplement R2 S2 'All main periods are 2 s' |  |
| `sensor_sample_period_s` | 원고·보충자료 | 2.0 | Supplement R2 S2 'All main periods are 2 s' | the public base config samples every sensor at 1.0 s; this experiment applies 2 s to every control channel |
| `manual_hot_start_s` | 원고·보충자료 | 60.0 | Supplement R2 S2 and S2.3 |  |
| `mode_after_hot_start` | 원고·보충자료 | cascade | Supplement R2 S2.3 |  |
| `manual_fuel_cmd_by_base_command` | 원고·보충자료 | {"0.55": 0.66, "0.50": 0.61} | Supplement R2 S2.3 | keys are the dimensionless base steam-valve opening, not a fraction of rated load |
| `manual_feedwater_opening` | 원고·보충자료 | 0.03 | Supplement R2 S2.3 |  |
| `manual_steam_command` | 이번 실험의 새 선택 | base_valve_command of the block | Supplement R2 S2.3 ('and the corresponding steam command') | the Supplement names a 'corresponding steam command' for the hold without a number; this experiment reads it as the block's base steam-valve opening (0.55 or 0.50) instead of the public config's 0.6 |
| `pressure_pi` | 원고·보충자료 | {"kp": 0.7, "ki": 0.02, "limits": [0.0, 1.0], "antiwindup_gain": 1.0} | Supplement R2 S2.3 |  |
| `level_pi` | 원고·보충자료 | {"kp": 3.0, "ki": 0.01, "limits": [-1.0, 1.0], "antiwindup_gain": 1.0} | Supplement R2 S2.3 (public config uses kp 0.8, ki 0.02, limits [0,1]) |  |
| `flow_pi` | 원고·보충자료 | {"kp": 0.3, "ki": 0.03, "limits": [0.0, 1.0], "antiwindup_gain": 1.0} | Supplement R2 S2.3 |  |
| `flow_setpoint_trim_gain` | 원고·보충자료 | q_f,sp = q_s,obs + 0.5 * (1.4 kg/s) * v_l | Supplement R2 eq. (S5) |  |
| `actuators` | 원고·보충자료 | {"lag_s": {"fuel": 2, "feedwater": 3, "steam": 0.5}, "rate_per_s": {"fuel": 0.8, "feedwat… | Supplement R2 S2.3 |  |
| `obs_feedback` | 원고·보충자료 | controller uses previous-step conditioned observations | Supplement R2 S2.3 |  |
| `obs_hold_policy` | 원고·보충자료 | {"max_hold_s": 10.0, "after_expiry": "unavailable; PID holds last output"} | Supplement R2 S2 (hold <= 10 s then unavailable) | post-expiry controller policy (PID holds last output) is the fix candidate's implementation |
| `blowdown` | 원고·보충자료 | 0.05 kg/s for the first 60 s of each 1800 s period | Supplement R2 S2 |  |
| `feedwater_temperature_C` | 원고·보충자료 | 60.0 | Manuscript R2 model section |  |
| `setpoints` | 원고·보충자료 | {"level_m": 0.85, "pressure_bar": 7.0} | Supplement R2 S2 ('Nominal pressure is 7 bar absolute, level setpoint 0.85 m') |  |
| `geometry_nominal` | 원고·보충자료 | {"drum_radius_m": 0.75, "drum_length_m": 5.0, "pressure_bar": 7.0, "steam_flow_kg_s": 1.4} | Supplement R2 S2 (radius 0.75 m, length 5 m, 7 bar, 1.4 kg/s) |  |
| `leak_law` | 원고·보충자료 | q_l = k * s(t) * sqrt(max(p_bar - 1, 0)), s linear 0->1 after onset over the progression … | Manuscript R2 model section |  |
| `sensor_table` | 원고·보충자료 | {"drum_pressure": {"tau_s": 0.2, "noise_std": 0.02, "dropout_p": 0.0005, "range_min": 0.0… | Supplement R2 Table S2 and the text below it | feedwater lag 0.5 s is the Supplement value, not the 0.3 s fallback of the development profile |
| `sensor_unstated_parameters` | 이번 실험의 새 선택 | {"feedwater_flow": {"bias": 0.0, "drift_per_hour": 0.0, "quality_flag_logic": "good"}} | this plan | the Supplement gives no bias, drift or quality logic for the feedwater channel and the public base config has no feedwater sensor; zero bias and drift and the finite/good quality path (the executed conditioner path named in Supplement S2) are set explicitly so no value is left to an engine default. The other three channels keep the public base values for keys the Supplement does not state |
| `pressure_level_protection_limits` | 공개 기본 설정 채택 | {"alarm": {"level_LLL": 0.45, "level_LL": 0.55, "level_H": 1.15, "level_HH": 1.3, "pressu… | simulator_source/configs/ab4_marine_aux.yaml safety.process | the original applied pressure/level limits are not available (rerun/rerun_plan.json: missing); this experiment adopts the public base config limits unchanged as its own setting. They are not known to equal the original limits |
| `protection_actions` | 원고·보충자료 | {"alarm_caps": {"fuel_cmd_max": 0.95, "fw_cmd_max": 0.95, "steam_demand_max": 0.95}, "tri… | Supplement R2 S2.3 (alarm command cap 0.95; trip commands zero with lockout) |  |
| `protection_enabled` | 공개 기본 설정 채택 | true | simulator_source/configs/ab4_marine_aux.yaml safety.enabled | the Supplement states that process alarms/trips act on idealised plant states; the switch itself is taken from the public base config |
| `fault_progress_actuation` | 원고·보충자료 | false | Supplement R2 S2 ('scheduler's oracle severity crossings are retained as labels but do not actuate') |  |
| `load_generator` | 공개 기본 설정 채택 | {"seed_tag": "boilerlens-reconstructed-2026-12", "noise_std": 0.025, "ramp_limit_per_min"… | simulator_source/configs/ab4_marine_aux.yaml scenario.load_follow | the original load tapes and generator settings are not available; noise_std and ramp_limit_per_min of the public base load-follow profile are adopted, around each block's preserved base command |
| `exogenous_stream_ids` | 이번 실험의 새 선택 | 블록별 값 12개 (plan.json 참조) | code/reconstructed_inputs.py rule_seed | original stream IDs are not available; new seeds are set once by the fixed rule int(sha256('<seed_tag>\|<block>\|<stream>')[:8], 16). They are not the original IDs |
| `load_realization` | 이번 실험의 새 선택 | 블록별 값 12개 (plan.json 참조) | code/reconstructed_inputs.py --write | full-length tapes are pre-generated from the new load seeds with the public LoadFollowProfile so both branches of a block read the same file; they are not the original tapes |
| `monitoring_start_s` | 보존 기록 | 1200.0 | data/episode_metadata.csv analysis_start_s |  |
| `state_detector_ewma_s` | 원고·보충자료 | 120.0 | Manuscript R2 (120 s EWMA); code/_common.py _compute_causal_b0_ewma |  |
| `window_s` | 보존 기록 | 600.0 | code/_common.py detect_sequential_alarms; Manuscript R2 |  |
| `persistence_s` | 보존 기록 | 600.0 | code/_common.py detect_sequential_alarms; Manuscript R2 |  |
| `renotify_s` | 보존 기록 | 1800.0 | code/_common.py detect_sequential_alarms cooldown_s |  |
| `calibration` | 보존 기록 | thresholds from D1-D4 normal monitoring rows; applied unchanged to E1-E8 | code/_common.py calibrate_thresholds_from_traces |  |
| `degradation_event` | 보존 기록 | {"rule": "applied feedwater command >= 0.95 and model internal drum level <= 0.75 m susta… | code/_common.py detect_functional_event; Supplement S1 endpoint definitions |  |
| `public_base_config` | 공개 기본 설정 채택 | {"path": "simulator_source/configs/ab4_marine_aux.yaml", "sha256": "2c6c330289008b27a3fc6… | simulator_source/configs/ab4_marine_aux.yaml | every engine setting not named in this plan (geometry, solver, setpoints, extra sensors, level instrumentation, controller step rates) is inherited unchanged from this file and listed per value in each run's provenance |
