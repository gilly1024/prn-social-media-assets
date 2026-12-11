import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from tools.prn_svg_preflight import validate

SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="24"><rect width="5" height="5"/></svg>'
INVALID = ('<?xml version="1.0\'?>', "<?xml version='1.0\"?>",
           '<?xml version="1.0" encoding="UTF-8\'?>',
           '<?xml\u00a0version="1.0"?>', '<?xml version="1.0"\u00a0?>')
VALID = ('<?xml version="1.0"?>', "<?xml version='1.0' encoding='utf-8'?>",
         '<?xml\tversion="1.0" encoding=\'UTF-8\'?>', '')


class DeclarationTests(unittest.TestCase):
    def test_malformed_declarations_match_xml_parser(self):
        for declaration in INVALID:
            raw = (declaration + SVG).encode('utf-8')
            with self.subTest(declaration=declaration):
                with self.assertRaises(ET.ParseError):
                    ET.fromstring(raw)
                with self.assertRaises(ValueError):
                    validate(raw, rights_cleared=True)

    def test_valid_declarations_and_bom(self):
        for declaration in VALID:
            for bom in (b'', b'\xef\xbb\xbf'):
                raw = bom + (declaration + SVG).encode('utf-8')
                with self.subTest(declaration=declaration, bom=bom):
                    ET.fromstring(raw)
                    result = validate(raw, rights_cleared=True)
                    self.assertEqual(result['decision'], 'PASS_GEOMETRY_PREFLIGHT_ONLY')
                    self.assertFalse(result['ready_to_publish'])

    def test_cli_refuses_malformed_without_modifying_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'illustration.svg'
            for declaration, expected in ((INVALID[0], 2), (VALID[0], 0)):
                raw = (declaration + SVG).encode('utf-8')
                path.write_bytes(raw)
                result = subprocess.run([sys.executable, 'tools/prn_svg_preflight.py',
                                         '--workspace', tmp, '--svg', str(path), '--rights-cleared'],
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(path.read_bytes(), raw)
                self.assertEqual(result.returncode, expected)
                self.assertFalse(json.loads(result.stdout)['ready_to_publish'])
