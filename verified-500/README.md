# Verified 500

PeakMind Code, Claude Code and DeepSeek Harness on all 500 tasks of SWE-bench Verified, all three with **DeepSeek V4.1 Flash 1214 on High**.

**State: finished.** It ran on 26 December 2026 from 05:00 to 18:28 UTC. The rules, the program and the task order were public before the first run, so that nobody can say afterwards that we chose what suits us.

## Result

| Program | Resolved | Mean time | Median time | Model cost per task |
|---|---:|---:|---:|---:|
| PeakMind Code | 403 of 500 (80.6 %) | 4.2 min | 3.2 min | 1.14 US cents |
| Claude Code | 400 of 500 (80.0 %) | 14.0 min | 3.6 min | 3.33 US cents |
| DeepSeek Harness | 410 of 500 (82.0 %) | 11.0 min | 3.7 min | 2.96 US cents |

**Please read these numbers with the [correction](#correction-27-december-2026) below:** Claude Code and DeepSeek Harness worked without the model's earlier thoughts, PeakMind Code with them.

By the [rules](RULES.md) set before the start:

- **Resolved tasks: no proven difference**, neither to Claude Code (chance of such a gap by luck 77 %) nor to DeepSeek Harness (38 %). PeakMind Code did not win this comparison: DeepSeek Harness resolved seven tasks more. PeakMind Code is at most 5 points behind either of them (95 % intervals of its lead: -2.0 to +3.2 and -4.1 to +1.3).
- **Faster and cheaper on average than both.** PeakMind Code needs 30 % of Claude Code's mean time and 38 % of DeepSeek Harness's, 34 % and 38 % of the model cost.

Two things belong next to these sentences:

- **On a typical task all three are about equally fast**, as the median shows. The mean differs because of the long runs: Claude Code used the whole hour on 52 tasks, DeepSeek Harness on 24, PeakMind Code on none. Without the 56 tasks on which one of them reached the limit, the means are 3.5, 8.5 and 6.8 minutes. A longer limit would change the times and could change the number of resolved tasks.
- **On the 315 tasks we had never run before**, PeakMind Code and Claude Code resolved 266 each, DeepSeek Harness 274. The gap to DeepSeek Harness is not proven there either (chance 18 %), but its interval reaches to 5.8 points behind.

All tables: [tables.md](tables.md). Every single task: [results.csv](results.csv).

## Correction, 27 December 2026

**Claude Code and DeepSeek Harness were at a disadvantage in this test. We noticed it only after the end.**

DeepSeek [says](https://api-docs.deepseek.com/guides/thinking_mode/) that once the model uses tools, its earlier thoughts have to be sent back with every later request. All three programs do that. But Engy has two addresses. Claude Code and DeepSeek Harness used `/v1/messages`, the one for Anthropic's format. It drops these thoughts without a word. PeakMind Code used `/v1/chat/completions`, which keeps them. So the other two had to begin to think from scratch in every step.

What shows it:

- **The published data.** Where the thoughts are kept, the input of a step grows by at least the whole answer before it. [usage.csv.gz](usage.csv.gz) lists the tokens of every model call. The input grew by less than that in 0 of 9,897 steps of PeakMind Code, in 9,868 of 18,300 of Claude Code (54 %) and in 7,580 of 15,654 of DeepSeek Harness (48 %). Not counted are small side requests (no thinking level, under 3,000 tokens) and steps where the input shrank, because a new or shortened conversation began.
- **A direct check.** We sent one real request of DeepSeek Harness twice: once with the six blocks of thoughts it contains (26,058 characters) and once without them. Engy counted 36,109 input tokens both times.
- **A new run.** Claude Code worked again on ten tasks of another benchmark, DeepSWE, this time through the address that keeps the thoughts. It solved 8 of them instead of 5, in 15.0 instead of 82.9 minutes and for 4.4 instead of 30.4 US cents on average. PeakMind Code had solved 8 of the same ten, in 20.2 minutes for 6.3 US cents. Ten tasks are few, but the direction is clear.

What it means:

- The numbers above are what we measured. None of them was changed.
- **"Faster and cheaper" holds for this setup, not for the programs.** With the thoughts, Claude Code and DeepSeek Harness would probably be faster and cheaper than shown here, and may resolve more tasks. How much that would be on these 500 tasks we do not know.
- PeakMind Code's own numbers are not affected.

Our next comparison, on all 113 tasks of DeepSWE, lets Claude Code keep the model's thoughts.

## What is in this folder

Interim results came about every 50 tasks. They are in the history of this folder and decided nothing.

**The known solutions** of all 500 tasks were graded in the same way before the first run. In our rooms 493 of them pass. [gradable.json](gradable.json) names the other seven, `evidence-known.zip` holds the logs and Cathedral's signed records.

- [RULES.md](RULES.md): what is compared, what counts, what we will say and what not
- [protocol.json](protocol.json): versions, limits and hashes
- [tasks.json](tasks.json): the 500 tasks in the order they are run
- `evidence/`: every grading's log and signed record, once results stand here
- [run/](run): the program that lets the three run and grades their patches
- [check.py](check.py): checks the results without executing any patch

~~~sh
python3 -I check.py                                 # hashes, sums, tables, signed records
python3 -I check.py --receipts                      # also the signatures, needs Cathedral's ctcli
python3 -I check.py --swebench verified.parquet     # also judges every log again, needs swebench==4.1.0 and pyarrow
~~~

## Changed after the start

**26 December 2026, 05:24 UTC, after 31 tasks had begun: a fault in our preparation of six tasks.** In astropy 7166, 7336, 7606, 7671, 8707 and 8872 the project holds a git submodule. Its folder points to a git directory that our fresh copy does not have. `git status` and `git add` then fail in the whole project, so no program's change could have been collected. The preparation now removes these pointers, for all three programs alike (`project()` in [run/programs.py](run/programs.py)). Two of the six tasks had begun, 7671 and 8707. All three programs run them again from the start, and the first runs do not count, whatever their result was. The image of every other project version was then checked: only these six are affected. Rules, versions, limits and task order stay as they were.

## Single runs that need a word

- **DeepSeek Harness, matplotlib 24026:** the run was killed after 489 seconds (exit code 137), in the middle of a Python command of its own. By the rules a crash counts and is not repeated, and the patch it had written by then is graded. The column "at the time limit" counts this run too, because it goes by the exit code. All other runs there used the whole hour.
- **Repeated once, because the room service failed:** DeepSeek Harness on django 13449 (the service answered HTTP 409) and PeakMind Code on django 11211 (no room came up). The reasons are in [repeats.csv](repeats.csv).

This is our own test. It is not an entry on the official SWE-bench leaderboard.
