"""Audit the archived run without executing a prediction.

Run with Python 3.10+ and without -O. Optional checks require ctcli or swebench.
"""
import argparse
import collections
import csv
import hashlib
import json
import re
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
VARIANTS = ('peakmind_dsh_v3', 'deepseek_cli', 'peakmind_dsh')
ARK = '4c6598d19c18719c5dfd4a7d335f674e5bfe1d8f800cea2cf270c10d103db2f1'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def csv_rows(name):
    with (HERE / name).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def manifest():
    files = set()
    for line in (HERE / 'SHA256SUMS').read_text().splitlines():
        digest, name = line.split('  ', 1)
        p = HERE / name
        assert p.resolve().is_relative_to(HERE) and p.is_file() and not p.is_symlink(), name
        assert sha(p.read_bytes()) == digest, name
        assert name not in files
        files.add(name)
    assert files == {str(p.relative_to(HERE).as_posix()) for p in HERE.rglob('*')
                     if p.is_file() and p.name != 'SHA256SUMS' and '__pycache__' not in p.parts}
    print('Checksums matched for', len(files), 'files. Check the external archive hash separately.')


def receipt(row, directory, options, spec, apply_failure=False):
    path = directory / 'evidence.json'
    bundle = read(path)
    entries = bundle['cathedral_receipts']['receipts']
    assert bundle['complete'] and bundle['sealed_pool']
    assert bundle['guest_receipts']['capture'] == 'full', path
    expected_events = ['sandbox.create'] + ['sandbox.file.put'] * 3
    expected_events += ['sandbox.exec.start', 'sandbox.exec.finish'] * (1 if apply_failure else 2)
    assert [e['action'] for e in entries] == expected_events + ['sandbox.delete'], path
    create = entries[0]
    assert create['action'] == 'sandbox.create' and create['network'] == 'deny_all'
    puts = {e['path']: e['content_sha256'] for e in entries if e['action'] == 'sandbox.file.put'}
    assert puts == {'/work/candidate.patch': row['patch_sha256'],
                    '/work/apply.sh': sha((HERE / 'apply.sh').read_bytes()),
                    '/work/eval.sh': row['eval_sha256']}, path
    commands = read(HERE / 'commands.json')
    if apply_failure:
        commands = commands[:1]
    expected = [sha(json.dumps(cmd, separators=(',', ':')).encode()) for cmd in commands]
    assert [e['command_sha256'] for e in entries if e['action'] == 'sandbox.exec.start'] == expected
    finishes = [e for e in entries if e['action'] == 'sandbox.exec.finish']
    if apply_failure:
        assert finishes[0]['exit_code'] == 42 and not row['test_log_sha256']
    else:
        assert finishes[0]['exit_code'] == 0
        assert row['test_log_sha256'] == sha((directory / 'test.log').read_bytes())
    args = []
    for event, file in zip(finishes, ('apply.log', 'test.log')):
        assert event['stdout_sha256'] == sha((directory / file).read_bytes())
        args += ['--stdout', str(event['n']) + '=' + str(directory / file)]
    if spec:
        assert create['image'].endswith(spec.instance_image_key), path
        assert sha(spec.eval_script.encode()) == puts['/work/eval.sh'], path
    if options.receipts:
        trust = options.trust or HERE / 'trust'
        proc = subprocess.run(['ctcli', 'receipt', 'verify', '--bundle', str(path),
                              '--trusted-keys-file', str(trust / 'customer-receipt-trusted-keys.json'),
                              '--approved-list', str(trust / 'approved-measurements.json'),
                              '--ark-sha256', ARK, '--require-outputs', *args],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=90)
        if proc.returncode != 0:
            raise RuntimeError(f'{path} failed offline verification. {proc.stdout[:500]}')


def spec_for(task):
    from swebench.harness.constants import MAP_REPO_TO_EXT, MAP_REPO_VERSION_TO_SPECS
    from swebench.harness.test_spec.test_spec import TestSpec
    from swebench.harness.test_spec.create_scripts import make_eval_script_list
    repo, version = task['repo'], task['version']
    conf = MAP_REPO_VERSION_TO_SPECS[repo][version]
    cmds = make_eval_script_list(task, conf, 'testbed', '/testbed', task['base_commit'], task['test_patch'])
    def cases(key):
        x = task[key]
        return json.loads(x) if type(x) is str else x
    return TestSpec(instance_id=task['instance_id'], repo=repo, version=version,
                    eval_script_list=cmds, repo_script_list=[], env_script_list=[],
                    arch='x86_64', language=MAP_REPO_TO_EXT[repo],
                    docker_specs=conf.get('docker_specs', {}), namespace='swebench',
                    FAIL_TO_PASS=cases('FAIL_TO_PASS'), PASS_TO_PASS=cases('PASS_TO_PASS'))


def main():
    if not __debug__:
        raise RuntimeError('Run without -O to keep assertions enabled')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipts', action='store_true', help='verify Cathedral signatures and AMD chain offline')
    parser.add_argument('--trust', type=Path, help='directory with independently sourced Cathedral JSON files')
    parser.add_argument('--swebench', type=Path, help='SWE-bench Verified test parquet for independent log scoring')
    opts = parser.parse_args()
    manifest()
    config = read(HERE / 'protocol.json')
    tasks = {r['instance_id']: r for r in read(HERE / 'tasks.json')}
    specs = {}
    if opts.swebench:
        import pyarrow.parquet as pq
        import swebench
        from swebench.harness.grading import get_eval_report
        assert swebench.__version__ == '4.1.0'
        assert sha(opts.swebench.read_bytes()) == config['dataset_sha256']
        for t in pq.read_table(opts.swebench).to_pylist():
            iid = t['instance_id']
            if iid in tasks:
                assert all(t[k] == v for k, v in tasks[iid].items())
                specs[iid] = spec_for(t)
        assert set(specs) == set(tasks)
    rows = csv_rows('measurements.csv')
    usage = csv_rows('usage.csv')
    calls = collections.defaultdict(list)
    for c in usage:
        calls[c['variant'], c['instance_id']].append(c)
    n = len(tasks)
    assert n == config['n'] == 50 and len(rows) == len(VARIANTS)*n
    assert set(calls) == {(v, iid) for iid in tasks for v in VARIANTS}
    results = {}
    verified = 0
    history = csv_rows('export_history.csv')
    previous = {h['instance_id']: h for h in history}
    assert len(history) == len(previous) and set(previous) <= set(tasks)
    initial = extra_logs = 0
    for v in VARIANTS:
        preds = [json.loads(s) for s in (HERE / (v+'.jsonl')).read_text().splitlines()]
        patches = {r['instance_id']: r['model_patch'] for r in preds}
        assert len(preds) == n and set(patches) == set(tasks)
        group = [r for r in rows if r['variant'] == v]
        assert {r['instance_id'] for r in group} == set(tasks)
        stats = collections.Counter()
        for row in group:
            iid = row['instance_id']
            assert row['base_commit'] == tasks[iid]['base_commit']
            assert sha(patches[iid].encode()) == row['patch_sha256']
            entries = calls[v, iid]
            assert [int(e['call']) for e in entries] == list(range(1, len(entries)+1))
            assert all(e['model'] == config['model'] and e['effort'] == 'high' for e in entries)
            assert len(entries) == int(row['calls'])
            for k in ('input_tokens', 'cached_tokens', 'output_tokens'):
                assert sum(int(e[k] or 0) for e in entries) == int(row[k])
                stats[k] += int(row[k])
            stats['missing'] += sum(e['output_tokens'] == '' for e in entries)
            stats['calls'] += len(entries)
            if v == 'deepseek_cli':
                estimated = (int(row['input_tokens'])-int(row['cached_tokens'])) * 6e-8
                estimated += int(row['cached_tokens']) * 6e-9 + int(row['output_tokens']) * 2.4e-7
            else:
                estimated = sum(float(e['reported_usd'] or 0) for e in entries)
            assert abs(estimated - float(row['cost_usd'])) < 0.0000011, (v, iid)
            stats['model_usd'] += float(row['cost_usd'])
            stats['seconds'] += float(row['wall_s'])
            stats['timeout'] += row['timeout'] == 'True'
            ok = row['resolved'] == 'True'
            if not patches[iid]:
                assert not ok and row['grade_status'] == 'empty_patch'
                stats['empty'] += 1
                continue
            folder = HERE / 'evaluation' / v / iid
            receipt(row, folder, opts, specs.get(iid))
            verified += 1
            if row['grade_status'] == 'missing_deletion_target':
                assert not ok and 'No such file or directory' in (folder / 'apply.log').read_text()
            else:
                assert 'Reversed' not in (folder / 'apply.log').read_text()
                assert ok == all(row[k+'_passed'] == row[k+'_total'] for k in ('fail_to_pass','pass_to_pass'))
            if specs:
                pred = {'instance_id': iid, 'model_name_or_path': v, 'model_patch': patches[iid]}
                graded = get_eval_report(specs[iid], pred, str(folder/'test.log'), include_tests_status=True)[iid]
                assert bool(graded['resolved']) == ok, (v, iid)
            if v == 'peakmind_dsh':
                original_ok = ok
                if iid in previous:
                    before = previous[iid]
                    older = HERE / 'export_history' / iid
                    patch = (older / 'candidate.patch').read_bytes()
                    assert sha(patch) == before['patch_sha256'] != row['patch_sha256']
                    assert row['patch_sha256'] == before['corrected_sha256']
                    assert row['grade_status'] == before['corrected_status']
                    assert re.sub(rb'(?m)^(?:new|deleted) file mode 100644\n', b'', patches[iid].encode()) == patch
                    failed = before['original_status'] == 'patch_failed'
                    receipt(dict(before, eval_sha256=row['eval_sha256']), older, opts, specs.get(iid), failed)
                    original_ok = before['original_status'] == 'resolved'
                    if specs and not failed:
                        pred = dict(instance_id=iid, model_name_or_path=v, model_patch=patch.decode())
                        graded = get_eval_report(specs[iid], pred, str(older/'test.log'), include_tests_status=True)[iid]
                        assert bool(graded['resolved']) == original_ok, iid
                        extra_logs += 1
                initial += original_ok
            stats['solved'] += ok
        stats['total_tokens'] = stats['input_tokens'] + stats['output_tokens']
        stats['uncached_plus_output'] = stats['total_tokens'] - stats['cached_tokens']
        stats['mean_s'] = stats['seconds']/n
        results[v] = stats
        print(v, json.dumps(stats, indent=2))
    print('Historical DSH solved before file-mode restoration', initial, 'of', n)
    print('Only Git mode headers changed for', len(history), 'regraded exports')
    if opts.receipts:
        print(len(history), 'additional pre-correction receipt bundles passed local signature verification')
    if specs:
        print(extra_logs, 'additional pre-correction logs rescored')
    print(verified, 'nonempty patch and test log pairs checked')
    if opts.receipts:
        print(verified, 'signed grading receipts passed local signature verification')
    if specs:
        print(verified, 'test logs rescored with swebench 4.1.0')
    from decimal import Decimal
    from statistics import median
    v3, cli, prior = (results[v] for v in VARIANTS)
    assert (v3['solved'], cli['solved'], prior['solved']) == (28, 29, 28)
    assert v3['calls'] == 1119 and v3['missing'] == 0
    assert (cli['calls'], cli['missing']) == (2683, 11)
    assert (v3['timeout'], cli['timeout'], prior['timeout']) == (1, 20, 1)
    assert abs(v3['mean_s'] - 165.5208) < 1e-6
    assert abs(v3['model_usd'] - 0.664807) < 1e-6
    assert verified == 141
    current = [r for r in rows if r['variant'] == VARIANTS[0]]
    times = [float(r['wall_s']) for r in current]
    assert sum(t <= 180 for t in times) == 39
    assert median(times) == 113.08
    paused, = [r for r in current if r['timeout'] == 'True']
    assert paused['instance_id'] == 'django__django-11138'
    assert paused['resolved'] == 'True' and float(paused['wall_s']) >= 1500
    print('V3 median agent seconds', median(times))
    print('V3 mean seconds including setup', round(sum(float(r['wall_s']) + float(r['prepare_s']) for r in current) / n, 4))
    print('V3 resolved including one timed-out patch', v3['solved'])
    print('V3 resolved without a timeout', sum(r['resolved']=='True' and r['timeout']=='False' for r in current))
    print('V3 mean time reduction vs previous DSH', f"{100 * (1 - v3['mean_s'] / prior['mean_s']):.1f}%")
    estimates = csv_rows('estimates.csv')
    assert [r['model'] for r in estimates] == ['GPT-6.2 Sol', 'Claude Opus 5.5']
    counts = [v3['input_tokens'] - v3['cached_tokens'], v3['cached_tokens'], v3['output_tokens']]
    for r in estimates:
        assert [int(r[k]) for k in ('fresh_tokens', 'cache_reads', 'output_tokens')] == counts
        rates = [Decimal(r[k + '_usd_per_million']) for k in ('fresh', 'cache_read', 'output')]
        amount = sum(a * b for a,b in zip(counts, rates)) / Decimal(1_000_000)
        assert amount == Decimal(r['estimated_usd'])
        print('Estimated only, stored rates at V3 token counts', r['model'], amount)
    print('V3 reduction relative to the CLI')
    x, y = v3, cli
    for k in ('total_tokens','input_tokens','output_tokens','uncached_plus_output','model_usd','mean_s'):
        print(k, f"{100 * (1 - x[k]/y[k]):.1f}%")
    print('PASS')


if __name__ == '__main__':
    main()
