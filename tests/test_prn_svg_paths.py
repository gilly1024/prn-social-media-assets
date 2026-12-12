import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.prn_svg_preflight import read_bounded

RAW = b'<svg xmlns="http://www.w3.org/2000/svg" width="32" height="24"><rect/></svg>'


class SVGPathTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / 'workspace'
        self.root.mkdir()
        self.nested = self.root / 'nested'
        self.nested.mkdir()
        self.source = self.nested / 'source.svg'
        self.source.write_bytes(RAW)
        self.outside = self.base / 'outside.svg'
        self.outside.write_bytes(RAW)

    def cli(self, path, expected, workspace=None):
        result = subprocess.run([sys.executable, 'tools/prn_svg_preflight.py',
                                 '--workspace', str(workspace or self.root),
                                 '--svg', str(path), '--rights-cleared'],
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, expected, result.stderr or result.stdout)
        receipt = json.loads(result.stdout)
        self.assertFalse(receipt['ready_to_publish'])
        if expected == 0:
            self.assertEqual(receipt['sha256'], hashlib.sha256(RAW).hexdigest())
        else:
            self.assertEqual(receipt['decision'], 'REJECT')
        self.assertEqual(self.source.read_bytes(), RAW)
        self.assertEqual(self.outside.read_bytes(), RAW)

    def test_regular_nested_file_and_workspace_alias(self):
        self.cli(self.source, 0)
        alias = self.base / 'workspace-alias'
        alias.symlink_to(self.root, target_is_directory=True)
        self.cli(alias / 'nested' / 'source.svg', 0, alias)
        self.cli(self.source, 0, alias)

    def test_in_workspace_parent_symlink_refused(self):
        link = self.root / 'alias'
        link.symlink_to(self.nested, target_is_directory=True)
        self.cli(link / 'source.svg', 2)

    def test_outside_parent_symlink_and_direct_symlink_refused(self):
        link = self.root / 'escape'
        link.symlink_to(self.base, target_is_directory=True)
        self.cli(link / 'outside.svg', 2)
        direct = self.root / 'direct.svg'
        direct.symlink_to(self.source)
        self.cli(direct, 2)
        with self.assertRaises(ValueError):
            read_bounded(direct, self.root)

    def test_hardlinked_external_source_refused(self):
        linked = self.root / 'linked.svg'
        os.link(self.outside, linked)
        self.cli(linked, 2)

    def test_parent_traversal_refused_even_if_target_inside(self):
        self.cli(self.nested / '..' / 'nested' / 'source.svg', 2)

    def test_fifo_missing_and_external_refused(self):
        fifo = self.root / 'pipe.svg'
        os.mkfifo(fifo)
        self.cli(fifo, 2)
        self.cli(self.root / 'missing.svg', 2)
        self.cli(self.outside, 2)
