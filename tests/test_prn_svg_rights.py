import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAW = b'<svg xmlns="http://www.w3.org/2000/svg" width="32" height="24"><rect/></svg>'
RIGHTS_ERROR = 'explicit source/illustration rights required'
AUDITED_CLI = '''
import sys
from tools.prn_svg_preflight import main

def audit(event, args):
    if event == 'open' and isinstance(args[0], str):
        if args[0] == sys.argv[2] or args[0] == 'source.svg':
            print('WORKSPACE_OPEN:' + args[0], file=sys.stderr)

sys.addaudithook(audit)
raise SystemExit(main(sys.argv[1:]))
'''


class SVGRightsTests(unittest.TestCase):
    def test_no_rights_does_not_open_workspace_or_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'source.svg'
            source.write_bytes(RAW)
            command = [sys.executable, '-c', AUDITED_CLI,
                       '--workspace', tmp, '--svg', str(source)]
            denied = subprocess.run(command, capture_output=True, text=True, timeout=10)
            self.assertEqual(denied.returncode, 2)
            self.assertEqual(json.loads(denied.stdout)['reason'], RIGHTS_ERROR)
            self.assertNotIn('WORKSPACE_OPEN:', denied.stderr)
            # Positive control proves the audit hook sees actual workspace/source opens.
            allowed = subprocess.run(command + ['--rights-cleared'], capture_output=True,
                                     text=True, timeout=10)
            self.assertEqual(allowed.returncode, 0, allowed.stderr)
            self.assertIn('WORKSPACE_OPEN:' + tmp, allowed.stderr)
            self.assertIn('WORKSPACE_OPEN:source.svg', allowed.stderr)
            receipt = json.loads(allowed.stdout)
            self.assertEqual(receipt['sha256'], hashlib.sha256(RAW).hexdigest())
            self.assertFalse(receipt['ready_to_publish'])
            self.assertEqual(source.read_bytes(), RAW)

    def test_missing_rights_precedes_path_resolution(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / 'missing'
            for workspace in (Path(tmp), missing):
                with self.subTest(workspace=workspace):
                    result = subprocess.run([sys.executable, 'tools/prn_svg_preflight.py',
                                             '--workspace', str(workspace), '--svg', str(missing / 'source.svg')],
                                            capture_output=True, text=True, timeout=10)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(json.loads(result.stdout), {
                        'decision': 'REJECT', 'reason': RIGHTS_ERROR, 'ready_to_publish': False})
