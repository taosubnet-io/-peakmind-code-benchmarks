# Verified 500

PeakMind Code, Claude Code and DeepSeek Harness on all 500 tasks of SWE-bench Verified, all three with **DeepSeek V4.1 Flash 1214 on High**.

**State: announced, not yet run.** The rules, the program and the task order are public before the first run, so that nobody can say afterwards that we chose what suits us. The results will stand here, whatever they are.

**The known solutions** of all 500 tasks were graded in the same way before the first run. In our rooms 493 of them pass. [gradable.json](gradable.json) names the other seven, `evidence-known.zip` holds the logs and Cathedral's signed records.

- [RULES.md](RULES.md): what is compared, what counts, what we will say and what not
- [protocol.json](protocol.json): versions, limits and hashes
- [tasks.json](tasks.json): the 500 tasks in the order they are run
- [run/](run): the program that lets the three run and grades their patches
- [check.py](check.py): checks the results without executing any patch

~~~sh
python3 -I check.py                                 # hashes, sums, tables, signed records
python3 -I check.py --receipts                      # also the signatures, needs Cathedral's ctcli
python3 -I check.py --swebench verified.parquet     # also judges every log again, needs swebench==4.1.0 and pyarrow
~~~

This is our own test. It is not an entry on the official SWE-bench leaderboard.
