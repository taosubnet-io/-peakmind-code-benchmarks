"""Verify the bundled SWE-bench results offline. No prediction is executed."""

import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile


HERE = Path(__file__).resolve().parent
STEM = 'peakmind-v3-swe-verified-50'
DIGEST = '11f3cb28a6825de265a2b413bc7b9c61c08af6dc0fa5ccced926baf6eff094c5'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipts', action='store_true', help='also verify signatures using ctcli')
    parser.add_argument('--trust', type=Path, help='independent Cathedral trust directory')
    parser.add_argument('--swebench', type=Path, help='pinned Verified dataset file for rescoring')
    args = parser.parse_args()
    if args.trust and not args.receipts:
        parser.error('--trust requires --receipts')
    archive = HERE / (STEM + '.zip')
    if hashlib.sha256(archive.read_bytes()).hexdigest() != DIGEST:
        raise SystemExit('Evidence archive SHA-256 mismatch')
    with tempfile.TemporaryDirectory() as work:
        with zipfile.ZipFile(archive) as z:
            for name in z.namelist():
                if not name.startswith(STEM + '/') or '..' in Path(name).parts:
                    raise SystemExit('Invalid archive path')
            z.extractall(work)
        evidence = Path(work) / STEM
        for name in ('measurements.csv', 'usage.csv', 'estimates.csv', 'tasks.json', 'export_history.csv',
                     'verify.py', 'METHOD.md'):
            source = evidence / ('README.md' if name == 'METHOD.md' else name)
            if (HERE / name).read_bytes() != source.read_bytes():
                raise SystemExit(f'{name} differs from the evidence archive')
        command = [sys.executable, '-I', str(evidence / 'verify.py')]
        if args.receipts:
            command.append('--receipts')
        if args.trust:
            command.extend(['--trust', str(args.trust.resolve())])
        if args.swebench:
            command.extend(['--swebench', str(args.swebench.resolve())])
        return subprocess.run(command, cwd=work).returncode


if __name__ == '__main__':
    sys.exit(main())
