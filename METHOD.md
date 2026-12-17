# PeakMind Code DSH V3 · Benchmark method

On 50 selected SWE-bench Verified issues, **V3 averaged 165.5208 seconds per task (2m 46s)** and 184.9468 seconds including setup. Median agent time was 113.08 seconds. The same 50 tasks were used for iterative development. This self-run sample cannot establish quality on unseen tasks or an official leaderboard position.

| Configuration | Patches resolved | Mean agent time | 25-minute timeouts | Model spend in USD |
|---|---:|---:|---:|---:|
| PeakMind Code DSH V3 | 28/50 | 165.5 s | 1 | 0.664807 reported |
| DeepSeek CLI | 29/50 | 896.0 s | 20 | 2.706414 estimated |
| Historical PeakMind DSH | 28/50 | 283.2 s | 1 | 1.256722 reported |

### What changed

V3 gives the agent a planning target of twelve replies and 150 seconds before verification. It uses progress cues based on edits, reproduction and test results. It encourages grouped file reads, focused regression tests and rerunning the same checks. Certain short inline Python diagnostic commands default to 20 seconds unless the agent supplies a limit. The planning target does not stop the task. The same 25-minute ceiling applies to all attempts. The worker used an isolated test setup with simulated account and GitHub integration, real model calls and real sandboxes. This is a benchmark of an experimental configuration.

We ran three separate iterations on these cases after the historical baseline. The first averaged 268.0 seconds with 28 solves, the second 226.2 seconds with 26 solves. V3 is the third full run, with one attempt per task. The archive documents V3 and the two earlier public baselines in full. It contains no best-of selection across attempts.

**Timeout accounting.** The V3 worker timed out on `django__django-11138` after 1,500.04 seconds. Its saved patch passed the one regression test and all 73 preservation tests in a fresh grader. That counts as a resolved patch. Of the 28 V3 solves, 27 reached the normal completion step. Without the timed-out solve the V3 count is 27/50. The earlier DSH timeout did not resolve its task. All attempts count in every headline time.

### Cost scenarios

The measurements are in USD across 50 tasks. V3 recorded 1,960,376 fresh input tokens, 51,100,928 cache-read tokens and 1,002,370 output tokens. Fresh input is the difference between total input and cached input. The Engy column uses the sum of reported charges, which may differ slightly from multiplying tokens by rates.

**Neither GPT-6.2 Sol nor Claude Opus 5.5 was run.** The two figures in `estimates.csv` are illustrative, using the exact V3 counts and stored SayGM gateway rates. Each estimate is the sum of token counts multiplied by the corresponding rates, divided by 1,000,000.

| Model | Fresh input per million | Cache reads per million | Output per million | Estimated USD |
|---|---:|---:|---:|---:|
| GPT-6.2 Sol | 0.824 | 0.0412 | 4.12 | 7.85 |
| Claude Opus 5.5 | 2.575 | 0.103 | 10.30 | 20.64 |

The Opus scenario prices all fresh input as cache writes at 1.25 times the base rate. These are stored gateway assumptions and do not represent current official vendor quotes. Actual workloads may tokenize, cache, solve and bill differently. The comparison excludes sandbox and grading fees.

## What you can check

1. Recalculate the claims from the per-call numbers in `usage.csv`. The no-dependency command below also checks every file against the manifest and links patch and log hashes to the receipt data. Run any unfamiliar script only after inspection, in an isolated environment.

```sh
python3 -I verify.py
```

2. Check the signatures on all 141 nonempty submissions across V3 and the two historical baselines. Each has a separate fresh grading sandbox. Nine CLI submissions had no patch, were recorded as failures and have no grading receipt. Use [Cathedral's verifier](https://cathedral.computer/docs/receipts/verify/) (tested with ctcli 0.6.6). Install it from Cathedral independently. The offline command pins the Genoa AMD root digest and uses the public signing keys and approved measurements in `trust/`. For a stronger check, download those JSON files independently and compare the archived keys and measurements. Trust lists can change.

```sh
python3 -I verify.py --receipts
mkdir -p ../independent-trust
curl -fsSL https://cathedral.computer/customer-receipt-trusted-keys.json -o ../independent-trust/customer-receipt-trusted-keys.json
curl -fsSL https://cathedral.computer/approved-measurements.json -o ../independent-trust/approved-measurements.json
python3 -I verify.py --receipts --trust ../independent-trust
```

3. Recompute the task outcomes using the official SWE-bench 4.1.0 test-log parser. This does not execute the predictions. It separately regenerates each evaluation script and checks its SHA-256 against the uploaded file. The pinned [public dataset](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified/resolve/c104f840cc67f8b6eec6f759ebc8b2693d585d4a/data/test-00000-of-00001.parquet) contains the original test definitions. Keep it outside the archive directory.

```sh
python3.12 -m venv ../audit-env
../audit-env/bin/python -m pip install swebench==4.1.0 pyarrow
curl -fL "$(cat source.txt)" -o ../verified.parquet
../audit-env/bin/python -I verify.py --swebench ../verified.parquet
```

4. For a fresh evaluation, use the [official instructions](https://www.swebench.com/SWE-bench/guides/evaluation/) with Docker on disposable, isolated x86-64 hosts without credentials or network access for the candidate code. These are untrusted predictions. Do not execute them directly on a workstation. Run the following in a separate working directory and adjust the paths. No model or provider keys are needed. For an empty prediction, count a failure even if the runner omits it from its report. Image tags may move. The receipts retain image details from the measured runs.

```sh
python -m swebench.harness.run_evaluation --dataset_name princeton-nlp/SWE-bench_Verified --split test --predictions_path /path/to/peakmind_dsh_v3.jsonl --max_workers 2 --run_id peakmind_audit
python -m swebench.harness.run_evaluation --dataset_name princeton-nlp/SWE-bench_Verified --split test --predictions_path /path/to/deepseek_cli.jsonl --max_workers 2 --run_id cli_audit
```

## Evidence boundaries

The signed evidence covers **grading**. It binds sandbox events, file and command digests, and test output. This can establish that a specific submitted patch and evaluation script went into a particular grader, and that the logs match its signed outputs. A receipt does not identify which model wrote the patch, establish that every attempted prediction was disclosed, or independently certify token usage, pricing, elapsed agent time or task selection. An archive hash detects changes relative to a previously shared digest. It does not authenticate the original claims by itself. Independent reruns are encouraged.

The three configurations ran at different times on the same base commits and issue text. All used Engy DeepSeek V4.1 Flash 1214 on High, DeepSeek Harness 0.3.0-rc.3, a 25-minute execution limit, 8 vCPU, 16 GiB RAM and fresh isolated Cathedral environments with outbound internet disabled. The prompt was the issue between "Resolve this GitHub issue in the repository:" and "The library's newer release or upstream fix is not available in this environment; solve it in the repository." Each separator was two line breaks.

The integrated versions used PeakMind's tools, validation and Chat Completions. The standalone `headless` profile used native tools inside the container with a private Messages relay. Each environment used its own system prompt and finalization behavior. All requested ZDR and EU/US routing. The application allows 160 rounds, the CLI relay allows 160 requests including auxiliary calls. The budget was USD 0.35 per session. CLI model cost uses the published per-million-token rates of USD 0.06 for uncached input, 0.006 for cached input and 0.24 for output. PeakMind uses reported model charges. Costs exclude sandbox charges. Input tokens include cached tokens exactly once.

The 50-case cohort includes all 45 Verified tasks rated at least one hour and five preselected medium tasks. The longest previous attempts were scheduled first. Earlier interim results favor longer cases. Agent time excludes provisioning and grading and includes unsolved attempts. Interrupted runs are graded on their final available workspace changes. Three of the first eight CLI sessions had simultaneous gaps of about five minutes. The test relay subsequently closed dropped connections promptly. See flags in `measurements.csv`. Incomplete responses and failed requests can lack final usage records. The test does not isolate a single change such as the effect of using native tools.

## Historical DSH patch export correction

The earlier DSH baseline initially solved 24/50. V3 exported Git mode headers from the start. No V3 patch was rewritten or regraded for this correction. Its external diff exporter dropped Git file-mode headers on some additions and deletions. We restored only these headers for all 13 affected patches and regraded them. This added 4 solves for a final 28/50. The historical file `peakmind_dsh.jsonl` contains those corrected baseline patches. A deletion of a nonexistent file on Django 14631 was counted as a failure. We used Git to export the standalone CLI's changes.

To inspect this correction, open `export_history.csv`. The `export_history/` directory contains the original patches and additional signed evidence of their first grading, including any failure to apply a patch. The verifier removes the added Git headers, requires byte-for-byte equality with each initial patch and links both versions to their own grading receipts. The optional checks also verify those signatures and rescore all available original test logs.

Evaluation ran in fresh isolated images with the commands in `commands.json`, with output merged and capped at 8 MiB. A test failure is scored by the parser, not by the command exit code alone.

The package excludes credentials, user conversations, private application code, model reasoning and gold solutions. Test output may contain source excerpts and test names. Treat this material as evaluation data. Do not put it into model training corpora. Upstream code and test content remain subject to their respective licenses. See `sources.csv` and `licenses/` for the upstream commits and notices.
