# PeakMind Code DSH V3

**2m 46s per task on average · 28/50 patches resolved · $0.66 in total model charges**

We ran PeakMind Code DSH V3 on the same 50 selected SWE-bench Verified issues as our earlier standalone DeepSeek CLI run. Both used **DeepSeek V4.1 Flash 1214 on High** via Engy. V3 used **84.4% fewer reported output tokens** and **81.5% less agent time**. The CLI solved one more task.

| All 50 attempts | PeakMind Code DSH V3 | DeepSeek CLI |
|---|---:|---:|
| Average agent time per task | **2m 46s** (165.5 s) | 14m 56s (896.0 s) |
| Resolved patches | **28/50** | 29/50 |
| Total model cost | $0.664807 reported | ~$2.7064 estimated |
| Reported output tokens | 1,002,370 | 6,439,038 |
| Reported tokens including cache reads | 54,063,674 | 160,461,359 |
| Reached the 25-minute limit | 1 | 20 |

V3 finished 39 attempts within three minutes. The median agent time was **1m 53s**. Including sandbox setup, the mean was **3m 05s**. The headline includes unsuccessful runs and timeouts and excludes setup and external grading. The two configurations solved 25 issues in common. V3 alone solved three, the CLI alone solved four, and neither solved 18.

**One V3 solve came from a timed-out run.** The saved patch for `django__django-11138` passed the external checks, including one regression and 73 preservation tests. V3 produced 27 resolved patches in runs that reached the normal completion step. The full 1,500 seconds count toward the average.

[Results graphic](peakmind-v3-results.png) · [Interactive report for offline use](index.html) · [Per-task results](measurements.csv) · [API usage](usage.csv) · [Signed grading evidence](peakmind-v3-swe-verified-50.zip) · [Verification output](peakmind-v3-swe-verified-50-check.txt)

## Announced: all 500 tasks

Next we let PeakMind Code, Claude Code and DeepSeek Harness solve **all 500 tasks of SWE-bench Verified**, with the same model, at the same time and under the same rules. The rules, the program and the task order are public before the first run: [verified-500](verified-500/README.md). The results will be published there, whatever they are.

**Result, 26 December 2026:** PeakMind Code resolved 403 of 500 tasks, Claude Code 400, DeepSeek Harness 410. These differences are not proven, they can be luck. On average PeakMind Code took 4.2 minutes per task, Claude Code 14.0 and DeepSeek Harness 11.0; on a typical task all three are about equally fast (median 3.2, 3.6 and 3.7 minutes). The model cost 1.14, 3.33 and 2.96 US cents per task. [Tables, evidence and what the test cannot show](verified-500/README.md).

## What would the same token counts cost?

| Model and gateway | USD for 50 tasks | Basis |
|---|---:|---|
| DeepSeek V4.1 Flash 1214 · Engy | **$0.66** | Reported charges for 1,119 V3 calls |
| GPT-6.2 Sol · SayGM | **~$7.85** | Estimate using V3 token counts |
| Claude Opus 5.5 · SayGM | **~$20.64** | Estimate using V3 token counts |

**GPT and Claude were not tested.** The [pricing calculations](estimates.csv) hold V3 usage fixed at 1,960,376 fresh input tokens, 51,100,928 cache-read tokens and 1,002,370 output tokens. They use stored SayGM gateway rates, including a 1.25× cache-write rate for fresh Opus input. Actual usage and prices may differ. All figures exclude sandbox and grading fees. The CLI estimate omits 11 of 2,683 requests that lacked final usage records.

## Previous PeakMind run

The [earlier DSH baseline](https://github.com/taosubnet-io/-peakmind-code-benchmarks/tree/af0ad5208ef87c23c39bfe6c6be7cdb58d9309e9) averaged **4m 43s** and resolved 28/50. V3 reduced mean time by **41.5%** relative to that baseline. It ran faster on 46 tasks, gained three solves and lost three. The new CSV files identify the current run as `peakmind_dsh_v3`, the CLI as `deepseek_cli` and the historical baseline as `peakmind_dsh`.

We used these tasks during development and ran the configurations at different times. This self-run sample is too small to establish equal quality on new tasks. It is separate from the official leaderboard. See [method, selection and limitations](METHOD.md), [task list](tasks.json) and [historical export corrections](export_history.csv).

## Verify the evidence

Read [check.py](check.py) and [verify.py](verify.py) before running them in an isolated environment. The basic check needs only Python 3.10+ and runs offline. It checks hashes and arithmetic without executing any prediction.

~~~sh
python3 -I check.py
~~~

For signature verification, install Cathedral’s `ctcli` independently. For rescoring, install SWE-bench 4.1.0 and obtain the pinned dataset following [METHOD.md](METHOD.md). The options can be combined.

~~~sh
python3 -I check.py --receipts --swebench ../verified.parquet
~~~

The archive includes signed grading records for **50 V3 patches**, 41 CLI patches and 50 historical DSH patches. Nine CLI attempts had no patch and count as failures. There are also 13 original grading records from before the historical export correction. The signatures cover the grading inputs and outputs. Runtime, usage, model attribution, selection and pricing are self-reported.

The [V3 archive checksum](peakmind-v3-swe-verified-50.sha256) is `11f3cb28a6825de265a2b413bc7b9c61c08af6dc0fa5ccced926baf6eff094c5`. Compare it with an independently shared copy when available. Upstream license files are in the archive.
