# DeepSWE 113

PeakMind Code and Claude Code on all 113 tasks of [DeepSWE v1.1](https://github.com/datacurve-ai/deep-swe), both with **DeepSeek V4.1 Flash 1214 on High**. The tasks are larger changes to 92 open-source projects in TypeScript, Go, Python, Rust and JavaScript.

**State on 27 December 2026: rules and program are published, the runs have not started.**

## What is in this folder

- [RULES.md](RULES.md): what is compared, what counts, what we will say and what not
- [protocol.json](protocol.json): versions, limits and hashes
- [tasks.json](tasks.json): the 113 tasks in the order they are run
- [gradable.json](gradable.json): whose known solution passes in our rooms, `evidence-known.zip` and `evidence-known-again.zip` with the logs and Cathedral's signed records of two gradings
- `evidence/`: every grading's log, reward and signed record, once results stand here
- [run/](run): the program that lets the two run and grades their patches
- [check.py](check.py): checks the results without executing any patch

~~~sh
python3 -I check.py                              # hashes, sums, tables, signed records
python3 -I check.py --receipts                   # also the signatures, needs Cathedral's ctcli
python3 -I check.py --deepswe ../../deep-swe     # also DeepSWE's own tests and solutions, needs a clone at the commit in protocol.json
~~~

This is our own test. It is not an entry on the DeepSWE leaderboard.
