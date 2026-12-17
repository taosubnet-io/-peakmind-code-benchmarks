# PeakMind Code with DSH vs. the standalone DeepSeek CLI

Final results for the 50 preselected cases. This is a self-run comparison on selected SWE-bench Verified problems. It is not an official leaderboard result or an endorsement by DeepSeek, SWE-bench or Cathedral.

| Measurement | PeakMind Code with DSH | DeepSeek CLI |
|---|---:|---:|
| Tasks solved | 28/50 | 29/50 |
| Mean runtime in seconds | 283.2 | 896.0 |
| Reached the 25-minute limit | 1 | 20 |
| Model spend, USD | 1.2567 reported | 2.7064 estimated |

PeakMind Code with DSH used 75.2% fewer reported output tokens and 25.0% fewer tokens including input cache hits. Estimated model spend was 53.6% lower. These are aggregate differences relative to the CLI on the selected cases. Missing usage on 11 of 2683 CLI requests was excluded from the totals. One run per task does not establish equivalence or a universal speed or quality advantage.

## What you can check

1. Recalculate the claims from the per-call numbers in `usage.csv`. The no-dependency command below also checks every file against the manifest and links patch and log hashes to the receipt data. Run any unfamiliar script only after inspection, in an isolated environment.

```sh
python3 -I verify.py
```

2. Check the signatures on the 91 nonempty submissions. Each has a separate fresh grading sandbox. 9 submissions had no patch, were recorded as failures and have no grading receipt. Use [Cathedral's verifier](https://cathedral.computer/docs/receipts/verify/) (tested with ctcli 0.6.6). Install it from Cathedral independently. The offline command pins the Genoa AMD root digest and uses the public signing keys and approved measurements in `trust/`. For a stronger check, download those JSON files independently and compare the archived keys and measurements. Trust lists can change.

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
python -m swebench.harness.run_evaluation --dataset_name princeton-nlp/SWE-bench_Verified --split test --predictions_path /path/to/peakmind_dsh.jsonl --max_workers 2 --run_id peakmind_audit
python -m swebench.harness.run_evaluation --dataset_name princeton-nlp/SWE-bench_Verified --split test --predictions_path /path/to/deepseek_cli.jsonl --max_workers 2 --run_id cli_audit
```

## Evidence boundaries

The signed evidence covers **grading**. It binds sandbox events, file and command digests, and test output. This can establish that a specific submitted patch and evaluation script went into a particular grader, and that the logs match its signed outputs. A receipt does not identify which model wrote the patch, establish that every attempted prediction was disclosed, or independently certify token usage, pricing, elapsed agent time or task selection. An archive hash detects changes relative to a previously shared digest. It does not authenticate the original claims by itself. Independent reruns are encouraged.

The two configurations ran at different times on the same base commits and issue text. Both used Engy DeepSeek V4.1 Flash 1214 on High, DeepSeek Harness 0.3.0-rc.3, a 25-minute execution limit, 8 vCPU, 16 GiB RAM and fresh isolated Cathedral environments with outbound internet disabled. The prompt was the issue between "Resolve this GitHub issue in the repository:" and "The library's newer release or upstream fix is not available in this environment; solve it in the repository." Each separator was two line breaks.

The integrated version used PeakMind's tools, validation and Chat Completions. The standalone `headless` profile used native tools inside the container with a private Messages relay. Each environment used its own system prompt and finalization behavior. Both requested ZDR and EU/US routing. The application allows 160 rounds, the CLI relay allows 160 requests including auxiliary calls. The budget was USD 0.35 per session. CLI model cost uses the published per-million-token rates of USD 0.06 for uncached input, 0.006 for cached input and 0.24 for output. PeakMind uses reported model charges. Costs exclude sandbox charges. Input tokens include cached tokens exactly once.

The 50-case cohort includes all 45 Verified tasks rated at least one hour and five preselected medium tasks. The longest previous attempts were scheduled first. Earlier interim results favor longer cases. Agent time excludes provisioning and grading and includes unsolved attempts. Interrupted runs are graded on their final available workspace changes. Three of the first eight CLI sessions had simultaneous gaps of about five minutes. The test relay subsequently closed dropped connections promptly. See flags in `measurements.csv`. Incomplete responses and failed requests can lack final usage records. The test does not isolate a single change such as the effect of using native tools.

## Patch export correction

PeakMind initially solved 24/50. Its external diff exporter dropped Git file-mode headers on some additions and deletions. We restored only these headers for all 13 affected patches and regraded them. This added 4 solves for a final 28/50. The predictions used above contain the corrected patches. A deletion of a nonexistent file on Django 14631 was counted as a failure. We used Git to export the standalone CLI's changes.

To inspect this correction, open `export_history.csv`. The `export_history/` directory contains the original patches and additional signed evidence of their first grading, including any failure to apply a patch. The verifier removes the added Git headers, requires byte-for-byte equality with each initial patch and links both versions to their own grading receipts. The optional checks also verify those signatures and rescore all available original test logs.

Evaluation ran in fresh isolated images with the commands in `commands.json`, with output merged and capped at 8 MiB. A test failure is scored by the parser, not by the command exit code alone.

The package excludes credentials, user conversations, private application code, model reasoning and gold solutions. Test output may contain source excerpts and test names. Treat this material as evaluation data. Do not put it into model training corpora. Upstream code and test content remain subject to their respective licenses. See `sources.csv` and `licenses/` for the upstream commits and notices.
