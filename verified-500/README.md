# Verified 500

PeakMind Code, Claude Code and DeepSeek Harness on all 500 tasks of SWE-bench Verified, all three with **DeepSeek V4.1 Flash 1214 on High**.

**State: running since 26 December 2026, 05:00 UTC.** The rules, the program and the task order were public before the first run, so that nobody can say afterwards that we chose what suits us. The results will stand here, whatever they are.

Interim results come about every 50 tasks: [tables.md](tables.md) counts the tasks that all three have finished so far, in the fixed order of [tasks.json](tasks.json). They still move, and only the table over all 500 tasks is the result.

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

This is our own test. It is not an entry on the official SWE-bench leaderboard.
