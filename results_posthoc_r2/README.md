[Home](../README.md) · [Preserved R2 results](../results/README.md)

# Post-hoc policy analysis of existing records (기존 기록의 사후 정책 분석)

These tables are recomputed from the **preserved R2 tables** by
[`code/posthoc_alarm_policies.py`](../code/posthoc_alarm_policies.py). No simulation was run and
nothing in `results/` is changed. They are not results of the fix-candidate simulator.

```bash
python -B code/posthoc_alarm_policies.py --out results_posthoc_r2
python -B code/test_posthoc_policies.py
```

## Policies

| Policy | Rule | First alarm |
|---|---|---|
| P1 | Preserved combined rule: common threshold, `max(zF, zD)` must stay above it for 600 s | as in `results/` |
| P2 | Common threshold; each component confirms its own 600 s persistence; OR of components | earliest component confirmation |
| P3 | Each component with its own development threshold; each confirms 600 s persistence; OR | earliest component confirmation |

`max(zF/θF, zD/θD) > 1` held for 600 s lets the exceeding component change during the window, so it is
not the same as P3.

## Files

| File | Content |
|---|---|
| `policy_first_alarms_by_block.csv` | E1–E8: first alarm and delay for S, F, D, C, P1–P3; same-block differences; leak progression `s(t)` at alarm; raw leak flow and steam flow are marked missing because the raw trajectories are not available |
| `policy_summary.csv` | Median, minimum and maximum delay over all eight evaluation blocks |
| `base_command_group_stats.csv` | The same statistics for base steam-valve command 0.55 (E1–E4) and 0.50 (E5–E8), with progression duration and leak coefficient. 0.55 and 0.50 are valve commands, not percentages of rated load |
| `normal_alarm_counts_by_split.csv` | Alarm counts in development and evaluation normal runs, kept separate. Monitoring timestamps are serially dependent and are not independent trials |
| `definitions_and_units.json` | Definitions, units, thresholds and the meaning of the 0.25128 command-residual threshold |

## Reading the results

- E5: P1, P2 and P3 first alarms at 11,762, 11,762 and 11,380 s. E6: 11,848, 11,856 and 11,158 s.
  The other six evaluation blocks are identical across policies. The median delay stays 75.9333 min.
- The demand threshold in command units is 0.25128: the difference between the 600 s trailing mean of
  the applied feedwater command and its normal reference fitted on the 600 s mean observed steam flow.
  It is not an instantaneous valve opening.
- No alarms in the normal records do not guarantee a false-alarm rate for an OR rule. Repeated alarms
  and a shared cooldown were not validated, so only first alarms are analysed.
- These numbers check the preserved tables. They are not a target the fixed simulator must reproduce.
