# PeakMind Code benchmarks

## DeepSeek Harness integration vs. standalone DeepSeek CLI

We tested both configurations on the **same 50 selected SWE-bench Verified issues**, with one attempt per issue. Both used DeepSeek V4.1 Flash 1214 on High via Engy. This is a self-run experiment, separate from the official leaderboard.

| Full sample | PeakMind Code with DSH | DeepSeek CLI |
| --- | ---: | ---: |
| Tasks solved | 28/50 | 29/50 |
| Mean agent runtime | 283.2 s | 896.0 s |
| Reached the 25-minute limit | 1 | 20 |
| Reported total tokens including cache | 120,420,893 | 160,461,359 |
| Reported output tokens | 1,595,979 | 6,439,038 |
| Model spend | $1.2567 reported | $2.7064 estimated |

PeakMind used 25.0% fewer reported tokens overall and 75.2% fewer output tokens. Mean agent time was 68.4% lower, including timeouts. Only the CLI solved five tasks and only PeakMind solved four. Both solved 24 and neither solved 17. The comparison does not establish equivalent quality.

## Inspect the data

- [All attempts](measurements.csv) and [per-request usage](usage.csv), including 11 missing usage reports out of 2,683 CLI requests.
- [Selected tasks](tasks.json) and [patch export corrections](export_history.csv). We restored omitted Git mode headers on 13 PeakMind patches. The original score was 24/50. The corrected score was 28/50. Both versions are included in the evidence.
- [Method and verification instructions](METHOD.md) cover the different tools and API protocols, sample selection, three roughly five-minute CLI pauses and limitations of this comparison.
- [Verification script for inspection](verify.py), [local check output](peakmind-swe-verified-50-check.txt) and [signed grading evidence](peakmind-swe-verified-50.zip). The script requires the files in the unzipped evidence directory.
- [Download the interactive HTML report](index.html) for offline viewing. It contains a copy of the evidence archive.

## Run the checks

Use Python 3.10 or later in an isolated environment. The default check needs no network, third-party packages, Docker or API keys. Review [check.py](check.py) and [verify.py](verify.py) before running them.

```sh
python3 -I check.py
```

This checks the pinned archive digest, compares the standalone data files with the archive, verifies file hashes and recalculates the reported results. It does not execute candidate patches or verify cryptographic signatures by default.

For signature verification, install Cathedral’s `ctcli` independently and run `python3 -I check.py --receipts`. To rescore the archived test logs using the official parser, follow the environment and dataset steps in [METHOD.md](METHOD.md) and run `python3 -I check.py --swebench ../verified.parquet`. Both options can be combined.

## Check the archive separately

The archive SHA-256 is `ba93ec7c01fe32018d37f28a21dd7ae6b2cde1cd8a2c8d96931768ac64d71d94`. Compare it with a separately shared digest when available. Inspect the verifier and use an isolated environment.

```sh
sha256sum --check peakmind-swe-verified-50.sha256
unzip peakmind-swe-verified-50.zip
cd peakmind-swe-verified-50
python3 -I verify.py
```

The default command checks file digests, patch changes and arithmetic. The optional signature and SWE-bench rescoring commands in [METHOD.md](METHOD.md) check the 91 nonempty submissions, as well as 13 original exports. Nine CLI attempts produced no patch and count as failures.

The receipts cover grading events and outputs. Token usage, agent time, pricing, authorship and selection are self-reported. Independent reviewers can regrade the supplied predictions on isolated machines. See the upstream licenses inside the archive before redistributing any material.
