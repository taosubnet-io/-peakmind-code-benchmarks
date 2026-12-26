# Rules, fixed before the first run

Three programs solve all 500 tasks of [SWE-bench Verified](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified) with the same model. These rules were published before the first run. Whatever comes out is published, also if PeakMind Code loses.

This is a test by the makers of PeakMind Code. It is no entry on the official SWE-bench leaderboard and was not checked by its team. Everything needed to check it is published here.

## What is compared

| Name in the files | Program | Version |
|---|---|---|
| `peakmind` | PeakMind Code, the version that was live on 26 December 2026 | commit `191be1e50`, SHA-256 of its server code in `protocol.json` |
| `claude` | Claude Code with DeepSeek 1214 | `@anthropic-ai/claude-code@2.1.358` |
| `dsh` | DeepSeek Harness with DeepSeek 1214 | `@deepseek-ai/dsh@0.3.0-rc.4` |

Both npm packages are the newest regular release on 26 December 2026. No version changes during the test.

**The model is the same for all three:** DeepSeek V4.1 Flash 1214, thinking level High, served by Engy. So this compares the programs around the model. It says nothing about Claude Code with Anthropic's own models, for which it is made.

## The same for all three

- **The order:** the text of the GitHub issue with one sentence before it and one after it (`ORDER` in `run/compare.py`). No hints, no names of tests.
- **The room:** a fresh Cathedral sandbox from the task's official SWE-bench image, 8 vCPU, 16 GiB RAM. The project stands at its start commit with the ten commits before it. Later commits are not in the room.
- **No internet** for the program and no web search. The fix is public, so a program with internet could look it up.
- **60 minutes per task.** Whoever is not finished then is stopped, and what is in the project by then is graded.
- **The same time.** Each task starts for all three at once, give or take the one or two minutes a room needs to be set up. Its place becomes free when all three are through. So all meet the same load of the model service.
- **One try.** No second run because of a bad result, no choice of the best of several.
- **Default settings.** Claude Code and DSH run in their own mode for unattended work, with all permissions inside the room.

## What differs

- PeakMind Code runs on its server and sends commands into the room. Claude Code and DSH run in the room. The time of PeakMind Code includes setting up its room, the time of the other two does not. That counts against PeakMind Code.
- PeakMind Code normally asks a second model, Claude Sonnet, for some builds. This is off here, so that only DeepSeek works.
- PeakMind Code is not public. Its patches, its model calls (time and tokens) and the grading are.

## The tasks

All 500 in the random order of `tasks.json` (`random.Random(500)`). **185 of them we had already run before this test** and marked `used_before`: 50 while an earlier version of PeakMind Code was being developed, 150 in a test of the finished version on 25 December 2026, 15 of them in both. The other 315 had never been run. Results are given for all 500 and for these 315. If the two differ, the 315 say more.

Before these rules were published we tried the runner on four tasks that are marked `used_before` (`scikit-learn__scikit-learn-14141`, `pytest-dev__pytest-7982`, `django__django-15503`, `django__django-14631`). Those runs do not count. The tasks are run again like all others.

## What we expect

On 60 tasks that we ran on 25 and 26 December 2026, PeakMind Code resolved 47, DeepSeek Harness 48 and Claude Code 44. That is no proven difference. PeakMind Code needed 4.1 minutes and 1.18 US cents of model cost per task on average, DeepSeek Harness 11.5 minutes and 2.85 cents, Claude Code 13.4 minutes and 3.17 cents. There PeakMind Code had 25 minutes per task. The other two had 60 minutes for the tasks they had not finished in 25. So we do not expect a clear lead in resolved tasks. We expect about the same number in less time and at lower cost, and this test shows whether that holds.

## The patch

The patch is the difference between the start commit and the project at the end, as git writes it. Test files that the task's own test patch replaces are left out, for all three alike. SWE-bench overwrites them anyway, and a new file of the same name would stop its test patch.

## Grading

Each patch is graded in a new room that knows nothing of the run, with the evaluation script and the parser of SWE-bench 4.1.0. A task is resolved when every test that has to turn green does and none that was green turns red. An empty patch, a patch that does not apply and a run without a result count as not resolved.

Cathedral signs a record of every grading: the image, the hash of the patch, of the script and of the test output. The records are published with the logs.

Before the runs, the known solutions of all 500 tasks were graded in the same way. Where a known solution does not pass in our rooms, no program can. These tasks stay in the 500 and count as not resolved for all three. A second table leaves them out.

## Repeats

A run starts again only when it says nothing about the program:

- the room could not be made, was not set up or was lost,
- the program could not be installed,
- the program ended with an error and the last answer of the model service was a refusal or an outage.

At most three repeats. Then the task counts as not resolved. When a service has an outage or our credit runs out, the whole test pauses and goes on later. Each repeat is listed with its reason in `repeats.csv`. Everything else counts, including crashes and the time limit.

## What we will say

The main figure is the number of resolved tasks out of 500. For each pair (PeakMind Code with Claude Code, PeakMind Code with DSH) we count the tasks that only one of the two resolved and apply the exact two-sided sign test (McNemar).

- We say **"better"** only where this chance is below 2.5 % (5 % split between two comparisons) and PeakMind Code is also ahead on the 315 tasks that had never been run.
- If this chance is below 2.5 % and the other program is ahead, we say that the other one is better.
- Otherwise we say "no proven difference". We add **"at most 5 points behind"** only where the whole 95 % interval of the lead lies above minus 5 percentage points.
- We say **"faster"** or **"cheaper"** only where the 95 % interval of the ratio of the mean times or mean model costs over the same tasks lies entirely below 100 %. If it lies entirely above, we say "slower" or "more expensive".

Mean and median time, model calls, tokens and model cost are given for all three. Cost is calculated for all three from their tokens at the same price: USD 0.06 per million new input tokens, 0.006 cached, 0.24 output. The rooms are not included. A model call that the time limit cut off is listed without tokens, for all three alike.

While the test runs we may publish interim results. They contain only tasks that all three have finished, and they decide nothing. The test does not end early because of them.

## What the test cannot show

- One run per task. A second run would give slightly different numbers.
- The tasks are public and old. The model may have seen some of them in its training. That holds for all three.
- The signed records prove the grading. Time, tokens and which program wrote a patch are our own statements.
- SWE-bench Verified consists of bug fixes in twelve Python projects. It says nothing about games, websites or other languages.

## Correction, 26 December 2026, 12:05 UTC

Everything above stands as it was before the test. One sentence in it is wrong: "Both npm packages are the newest regular release on 26 December 2026." That is right for Claude Code. For DSH it is not: `0.3.0-rc.5` had come out on 23 December, and we missed it. The test uses `0.3.0-rc.4` and stays with it to the end, because a change in the middle would mix two versions.

We compared the published files of 273 parts of both versions. 266 are identical. The other seven are the control of a desktop on macOS and on Windows, the PowerShell tool, three parts of the browser interface, and one file in which only the version number changed. A run without a screen on Linux, as in this test, uses none of the changed code. So we expect no effect on the result. Anyone can repeat this comparison from the npm registry.

The preview `0.4.0-alpha.2` of 26 December is a different matter: among other things it summarises long conversations later. It is not a regular release and is not part of this test.
