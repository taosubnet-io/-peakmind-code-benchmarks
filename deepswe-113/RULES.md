# Rules, fixed before the first run

PeakMind Code and Claude Code solve all 113 tasks of [DeepSWE v1.1](https://github.com/datacurve-ai/deep-swe) with the same model. These rules were published before the first run. Whatever comes out is published, also if PeakMind Code loses.

This is a test by the makers of PeakMind Code. It is no entry on the DeepSWE leaderboard and was not checked by its team. Everything needed to check it is published here.

## What is compared

| Name in the files | Program | Version |
|---|---|---|
| `peakmind` | PeakMind Code, the version that is live since 27 December 2026, 04:43 UTC | commit `2a3414483`, SHA-256 of its server code in `protocol.json` |
| `claude` | Claude Code with DeepSeek 1214 | `@anthropic-ai/claude-code@2.1.358`, the newest release on 27 December 2026 |

No version changes during the test.

**The model is the same for both:** DeepSeek V4.1 Flash 1214, thinking level High, served by Engy. So this compares the programs around the model. It says nothing about Claude Code with Anthropic's own models, for which it is made.

## Claude Code keeps the model's thoughts here

In our [comparison on 500 tasks](../verified-500/README.md) it did not, and we found out only afterwards. DeepSeek [says](https://api-docs.deepseek.com/guides/thinking_mode/) that the model's earlier thoughts have to be sent back with every later request once it uses tools. Claude Code does that, in Anthropic's format. Engy's address for this format, `/v1/messages`, drops them without a word. PeakMind Code uses Engy's other address, `/v1/chat/completions`, which keeps them.

So in this test every request of Claude Code is translated to that address, thoughts included, and the answer is translated back ([run/kept_thoughts.py](run/kept_thoughts.py)). The program itself, its instructions, its tools and its order stay as they are. This makes a big difference: see "What we expect".

## The same for both

- **The order:** the task's `instruction.md`, word for word. No hints, no names of tests.
- **The room:** a fresh Cathedral sandbox from the task's own image, 8 vCPU, 16 GiB RAM. DeepSWE itself gives 2 CPUs and 8 GiB. The project stands at its start commit with the ten commits before it. The programs work as an ordinary user, not as root, with the settings of the task's image, so that they can run the project's tests as the grading does. No solution and no hidden test is ever in the room.
- **No internet** for the program and no web search, as DeepSWE asks.
- **Three hours per task**, DeepSWE's own limit. Whoever is not finished then is stopped, and what is in the project by then is graded.
- **The same time.** Each task starts for both at once, give or take the one or two minutes a room needs to be set up. Its place becomes free when both are through. Up to 18 tasks run at the same time.
- **One try.** No second run because of a bad result, no choice of the best of several.
- **Default settings.** Claude Code runs in its own mode for unattended work, with all permissions inside the room.

## What differs

- PeakMind Code runs on its server and sends commands into the room. Claude Code runs in the room. The time of PeakMind Code includes setting up its room, the time of Claude Code does not. That counts against PeakMind Code by a minute or two.
- PeakMind Code normally asks a second model, Claude Sonnet, for some builds. This is off here, so that only DeepSeek works.
- PeakMind Code is not public. Its patches, its model calls (time and tokens) and the grading are.

## The tasks

All 113 in the random order of `tasks.json` (`random.Random(20261227)`): 35 in TypeScript, 34 in Go, 34 in Python, 5 in Rust, 5 in JavaScript. **Ten of them we had tried before** on 26 December 2026, two of these once more on 27 December as a rehearsal. They are marked `tried_before`, their runs do not count, and they are run again like all others. The other 103 had never been run by us. Results are given for all 113 and for these 103. If the two differ, the 103 say more.

## What we expect

| The ten tasks we tried before | Solved | Mean time | Model cost per task |
|---|---:|---:|---:|
| PeakMind Code | 8 | 20.2 min | 6.3 US cents |
| Claude Code, thoughts dropped by Engy | 5 | 82.9 min | 30.4 US cents |
| Claude Code, thoughts kept as in this test | 8 | 15.0 min | 4.4 US cents |

So we expect about as many solved tasks from both, and that **Claude Code will be somewhat faster and cheaper than PeakMind Code**. We run the test to know, not to look good.

DeepSeek's own [chart](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214) for this model shows about 83 % on DeepSWE v1.1 with High, measured with Claude Code. We read that off a picture. Our numbers are not directly comparable with it: the service, the rooms and the way of asking differ.

## The patch

The patch is the difference between the start commit and the project at the end, as git writes it, whether the program committed its work or not. Files that git ignored at the start stay out.

## Grading

Each patch is graded in a new room that knows nothing of the run, with the task's own `tests/test.sh` and `grader.py`, without internet, with DeepSWE's limit of 30 minutes. **Solved** means that DeepSWE's grader gives the reward 1: every test of the new behaviour passes and none that passed before fails. An empty patch, a patch that does not apply and a run without a result count as not solved. When the tests end without a reward, because they reach the limit or break, the patch is graded once more in another room. Without a reward then too it counts as not solved.

Cathedral signs a record of every grading: the image, the hash of the patch, of the tests, of the commands, of the reward and of the test output. The records are published with the logs.

Before the runs we graded DeepSWE's own solutions of all 113 tasks in the same way, twice. The first time all 113 passed, the second time 112. Without any solution none of the 113 passes. The logs and signed records of the two gradings are in `evidence-known.zip` and `evidence-known-again.zip`.

**One task is graded up to three times.** The solution of `dynamodb-toolbox-lazy-recursive-schemas` failed the second time, because one of its tests loads the whole library and has five seconds for that. In our rooms this sometimes takes longer: we graded this solution six times in all, and one of these gradings failed, only because of this one test. So a patch of this task that fails is graded again, up to three gradings in all, for both programs alike. It counts as solved when one of them passes. All of these gradings are published. For every other task the first grading with a reward counts.

## Repeats

A run starts again only when it says nothing about the program:

- the room could not be made, was not set up or was lost,
- the program could not be installed,
- the program ended with an error and the last answer of the model service was a refusal or an outage.

At most three repeats. Then the task counts as not solved. When a service has an outage or our credit runs out, the whole test pauses and goes on later. Each repeat is listed with its reason in `repeats.csv`. Everything else counts, including crashes and the time limit.

## What we will say

The main figure is the number of solved tasks out of 113. We count the tasks that only one of the two solved and apply the exact two-sided sign test (McNemar).

- We say **"better"** only where this chance is below 5 % and PeakMind Code is also ahead on the 103 tasks that we had never tried.
- If this chance is below 5 % and Claude Code is ahead, we say that Claude Code is better.
- Otherwise we say "no proven difference" and give the 95 % interval of the lead. With 113 tasks it is wide.
- We say **"faster"** or **"cheaper"** only where the 95 % interval of the ratio of the mean times or mean model costs over the same tasks lies entirely below 100 %. If it lies entirely above, we say "slower" or "more expensive".

Mean and median time, model calls, tokens and model cost are given for both. Cost is calculated from the tokens at the same price: USD 0.06 per million new input tokens, 0.006 cached, 0.24 output. The rooms are not included. A model call that the time limit cut off is listed without tokens, for both alike.

While the test runs we may publish interim results. They contain only tasks that both have finished, and they decide nothing. The test does not end early because of them.

## What the test cannot show

- One run per task. A second run would give slightly different numbers.
- The tasks are public. The model may have seen some of them in its training. That holds for both.
- The signed records prove the grading. Time, tokens and which program wrote a patch are our own statements.
- DeepSWE consists of larger changes to open-source projects. It says nothing about games or websites.
