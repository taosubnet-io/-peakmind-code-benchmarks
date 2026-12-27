# PeakMind Code on SWE-bench Verified

**All 500 tasks · 403 resolved · 4.2 minutes and 1.14 US cents of model cost per task on average**

On 26 December 2026, PeakMind Code, Claude Code and DeepSeek Harness each worked on all 500 tasks of [SWE-bench Verified](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified). All three used the same model, **DeepSeek V4.1 Flash 1214 on High**, at the same time and under the same rules. The [rules](verified-500/RULES.md), the program that ran the test and the task order were public before the first run.

| Program | Resolved | Mean time | Median time | Model cost per task |
|---|---:|---:|---:|---:|
| **PeakMind Code** | 403 of 500 (80.6 %) | **4.2 min** | 3.2 min | **1.14 US cents** |
| Claude Code | 400 of 500 (80.0 %) | 14.0 min | 3.6 min | 3.33 US cents |
| DeepSeek Harness | **410 of 500 (82.0 %)** | 11.0 min | 3.7 min | 2.96 US cents |

> [!IMPORTANT]
> **Correction, 27 December 2026: Claude Code and DeepSeek Harness were at a disadvantage here.** Both used Engy's address for Anthropic's format. We found out after the test that it drops the model's earlier thoughts, although both programs send them. PeakMind Code used another address, which keeps them. So the other two had to think from scratch in every step. With the thoughts they would probably be faster and cheaper than shown here, and may resolve more tasks. [What we found and what it means](verified-500/README.md#correction-27-december-2026)

- **Resolved tasks: no proven difference.** DeepSeek Harness resolved seven tasks more than PeakMind Code, and Claude Code three fewer. Gaps of this size can be luck.
- **PeakMind Code was faster and cheaper on average in this setup** (see the correction above). It needed 30 % of Claude Code's mean time and 38 % of DeepSeek Harness's, and 34 % and 38 % of their model cost.
- **On a typical task all three are about equally fast**, as the median shows. The averages differ because of the long runs: 52 runs of Claude Code and 24 of DeepSeek Harness used the whole hour, none of PeakMind Code did.
- **On the 315 tasks we had never run before**, PeakMind Code and Claude Code resolved 266 each, DeepSeek Harness 274.

[Full result and single cases](verified-500/README.md) · [All tables](verified-500/tables.md) · [Every task](verified-500/results.csv) · [Rules](verified-500/RULES.md)

<img src="peakmind-verified-500.png" width="560" alt="Bar charts of the table above: issues resolved, average time, typical time and model cost per task for PeakMind Code, Claude Code and DeepSeek Harness">

## DeepSWE: all 113 tasks, against Claude Code

On 27 December 2026 PeakMind Code and Claude Code worked on all 113 tasks of [DeepSWE v1.1](https://github.com/datacurve-ai/deep-swe), larger changes to 92 projects in five languages, again both with DeepSeek V4.1 Flash 1214 on High. This time Claude Code kept the model's earlier thoughts. The [rules](deepswe-113/RULES.md) and the program were public before the first run.

| Program | Solved | Mean time | Median time | Model cost per task |
|---|---:|---:|---:|---:|
| PeakMind Code | **88 of 113 (77.9 %)** | 24.7 min | 22.8 min | 7.4 US cents |
| Claude Code | 85 of 113 (75.2 %) | **14.5 min** | **11.9 min** | **5.2 US cents** |

- **Solved tasks: no proven difference.** A gap of this size can be luck.
- **Claude Code was faster and cheaper.** PeakMind Code needed 171 % of its mean time and 142 % of its model cost. That is one more sign that PeakMind Code's lead in time and cost on the 500 tasks above had much to do with the dropped thoughts.

[Full result, and what went differently than planned](deepswe-113/README.md) · [All tables](deepswe-113/tables.md) · [Every task](deepswe-113/results.csv)

## What this test cannot show

- **It does not show how fast and cheap Claude Code and DeepSeek Harness are when the model's thoughts are kept** (see the correction above).
- **It says nothing about Claude Code with Anthropic's own models**, for which it is made. Here it ran with DeepSeek.
- It is our own test, by the makers of PeakMind Code, and not an entry on the official SWE-bench leaderboard.
- Each program had one run per task. A second run would give slightly different numbers.
- The tasks are public bug fixes in twelve Python projects. The model may have seen some of them in training.
- Model cost is calculated from the tokens, at the same price for all three. The sandboxes are not included.

## Check it yourself

Every patch, every grading log and Cathedral's signed grading records are in [verified-500](verified-500). The check needs only Python 3 without extra packages, runs offline and does not execute any patch. Please read [check.py](verified-500/check.py) before you run it.

~~~sh
cd verified-500
python3 -I check.py
~~~

It checks the hashes, sums, tables and records. [The folder's README](verified-500/README.md#what-is-in-this-folder) shows how to verify the signatures and judge every log again. The signed records prove the grading. Time, tokens and which program wrote a patch are our own statements. PeakMind Code itself is not public.

## Earlier test: 50 tasks

On 17 December 2026 we published a smaller test on 50 selected tasks. PeakMind Code DSH V3 resolved 28 of them, the DeepSeek CLI 29. We had used these tasks during development, so the 500 above say more. [Result and evidence of the 50 tasks](verified-50.md) · [Method](METHOD.md)
