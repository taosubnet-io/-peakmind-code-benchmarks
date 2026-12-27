# DeepSWE 113

PeakMind Code and Claude Code on all 113 tasks of [DeepSWE v1.1](https://github.com/datacurve-ai/deep-swe), both with **DeepSeek V4.1 Flash 1214 on High**. The tasks are larger changes to 92 open-source projects in TypeScript, Go, Python, Rust and JavaScript.

**Result of 27 December 2026: no proven difference in solved tasks. Claude Code was faster and cheaper.**

| Program | Solved | Mean time | Median time | Model cost per task |
|---|---:|---:|---:|---:|
| PeakMind Code | **88 of 113 (77.9 %)** | 24.7 min | 22.8 min | 7.4 US cents |
| Claude Code | 85 of 113 (75.2 %) | **14.5 min** | **11.9 min** | **5.2 US cents** |

- **Solved tasks: no proven difference.** 14 tasks were solved only by PeakMind Code, 11 only by Claude Code. Luck alone makes a gap of at least this size in 69 of 100 cases. PeakMind Code's lead is 2.7 points, the 95 % interval goes from -6.0 to +11.3.
- **PeakMind Code was slower and more expensive.** It needed 171 % of Claude Code's mean time (95 % interval 158 to 184 %) and 142 % of its model cost (127 to 159 %).
- **On the 103 tasks we had never tried before** it is the same picture: 80 and 78 solved.
- **Many of the unsolved tasks were close.** In 13 of PeakMind Code's 25 and 14 of Claude Code's 28, all old tests passed and one or two of the new ones failed.

The [rules](RULES.md), the program and the order of the tasks were public before the first run started (05:50 UTC, the last one ended at 09:15 UTC). We had expected about this result and wrote so in the rules.

[All tables](tables.md) · [Every task](results.csv) · [Every model call](usage.csv.gz) · [Patches](predictions)

## What went differently than planned

**One run was repeated although our rules do not allow it.** In `ipython-session-bundle-replay` PeakMind Code crashed after 17 minutes. That was a mistake in PeakMind Code: a text with a rare line separator (U+2028) broke the line between two of its parts. Our own script that starts PeakMind Code tripped over the same character, reported a broken room, and the task was run again. But a crash counts. So the **first** run stands in the results, with the patch it had left: 16 of 17 new tests pass, not solved. The second run solved the task. It does **not** count and lies in [not-counted](not-counted). We corrected that script during the test, so that another crash of this kind would have been counted at once. PeakMind Code itself was not changed.

**One repeat was allowed.** The first room for `tomlkit-toml-table-converters` was never made, because the disk of the machine that started the runs was nearly full. Both repeats are listed in [repeats.csv](repeats.csv).

**PeakMind Code waited longer for its rooms than we had thought.** The rules say that its time includes "a minute or two" for this. It was 2.1 minutes on average, half of the runs waited less than 1.3 minutes, the longest 9.0. Six runs lost their room in the middle and got themselves a new one. The times above contain all of this, as the rules say. Without the waiting PeakMind Code would have needed 22.6 minutes on average, still 156 % of Claude Code's time. The seconds for each task are in [waited.csv](waited.csv).

**Three gradings had no result**, because the tests hung until the limit of 30 minutes: `pwntools-tube-multiplexing` with both patches and `gql-incremental-graphql-delivery` with PeakMind Code's. All three were graded a second time, hung again and count as not solved, as the rules say.

**15 of the 12,050 model calls came back without their number of tokens**, 13 of Claude Code and 2 of PeakMind Code. Their cost is missing in the sums. That is less than one percent.

## What is in this folder

- [RULES.md](RULES.md): what is compared, what counts, what we will say and what not
- [protocol.json](protocol.json): versions, limits and hashes
- [tasks.json](tasks.json): the 113 tasks in the order they were run
- [gradable.json](gradable.json): whose known solution passes in our rooms, `evidence-known.zip` and `evidence-known-again.zip` with the logs and Cathedral's signed records of two gradings
- [evidence/](evidence): every grading's log, reward and signed record
- [results.csv](results.csv), [usage.csv.gz](usage.csv.gz), [predictions/](predictions): every run, every model call, every patch
- [repeats.csv](repeats.csv), [waited.csv](waited.csv), [not-counted/](not-counted): see above
- [run/](run): the program that lets the two run and grades their patches
- [check.py](check.py): checks the results without executing any patch

~~~sh
python3 -I check.py                              # hashes, sums, tables, signed records
python3 -I check.py --receipts                   # also the signatures, needs Cathedral's ctcli
python3 -I check.py --deepswe ../../deep-swe     # also DeepSWE's own tests and solutions, needs a clone at the commit in protocol.json
~~~

## What this test cannot show

- Each program had one run per task. A second run would give slightly different numbers.
- It says nothing about Claude Code with Anthropic's own models, for which it is made. Here it ran with DeepSeek.
- The numbers cannot be set directly beside DeepSeek's own (about 83 %, read off [its chart](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214)): the service, the rooms and the way of asking differ.
- The signed records prove the grading. Time, tokens and which program wrote a patch are our own statements. PeakMind Code itself is not public.

This is our own test, by the makers of PeakMind Code. It is not an entry on the DeepSWE leaderboard.
