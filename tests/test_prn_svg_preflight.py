import tempfile
import unittest
from pathlib import Path
from tools.prn_svg_preflight import validate, read_bounded, MAX_BYTES

def svg(content, attrs='width="320" height="240"'):
    return ('<svg xmlns="http://www.w3.org/2000/svg" '+attrs+'>'+content+'</svg>').encode()

class SVGPreflight(unittest.TestCase):
    def check(self, raw):
        return validate(raw, rights_cleared=True)

    def test_basic_editable_graphic(self):
        r=self.check(svg('<g fill="#e37222"><rect x="0" y="0" width="300" height="200"/><path d="M 1 2 L 100 20 Z"/><circle cx="30" cy="30" r="5"/></g>'))
        self.assertEqual(r["decision"],"PASS_GEOMETRY_PREFLIGHT_ONLY")
        self.assertFalse(r["ready_to_publish"])
        self.assertFalse(r["render_tested"])

    def test_xml_declaration_and_viewbox(self):
        self.check(b'<?xml version="1.0" encoding="UTF-8"?>'+svg('<title>Test</title>', 'viewBox="0 0 320 240"'))

    def test_rights_required(self):
        with self.assertRaises(PermissionError):
            validate(svg('<rect/>'),rights_cleared=False)

    def test_dangerous_active_or_external_content(self):
        for item in ['<script>bad()</script>','<image href="https://example.test/a.png"/>',
                     '<use href="#x"/>','<foreignObject/>','<rect onload="bad()"/>',
                     '<rect style="fill:url(https://example.test/a)"/>',
                     '<rect fill="url(file:///private/foo)"/>','<rect xml:base="https://example.test"/>',
                     '<g xmlns="https://example.test"/>','<filter/>','<animate/>']:
            with self.subTest(item=item), self.assertRaises(ValueError):
                self.check(svg(item))

    def test_dtd_processing_instruction_and_non_utf8(self):
        for item in [b'<!DOCTYPE svg [<!ENTITY test "x">]>'+svg('<title>&test;</title>'),
                     b'<?xml-stylesheet href="https://example.test/a.css"?>'+svg('<rect/>'),
                     svg('<rect/>')+b'\xff']:
            with self.subTest(item=item), self.assertRaises(ValueError):
                self.check(item)

    def test_complexity_and_bounds(self):
        for item in [b'x'*(MAX_BYTES+1), svg('<g>'*35+'</g>'*35),
                     svg('<rect/>'*2050), svg('<rect/>','width="4097" height="1"'),
                     svg('<rect/>','viewBox="0 0 1e99 1"'),
                     svg('<path d="M 1e999 0"/>'), svg('<path d="M 1 2 '+('L 1 2 '*5000)+'"/>')]:
            with self.subTest(length=len(item)), self.assertRaises(ValueError):
                self.check(item)

    def test_malformed_svg(self):
        for item in [b'<svg/>',svg('<rect>bad</rect>'),svg('<rect opacity="2"/>'),
                     svg('<rect width="-3"/>'), svg('<path d="https://example.test"/>'),
                     svg('<rect/>','width="0" height="1"')]:
            with self.subTest(item=item), self.assertRaises(ValueError):
                self.check(item)

    def test_read_bounded_and_no_source_mutation(self):
        raw=svg('<rect/>')
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            p=root/'safe.svg'; p.write_bytes(raw)
            self.assertEqual(read_bounded(p,root),raw)
            link=root/'link.svg'; link.symlink_to(p)
            with self.assertRaises(ValueError):
                read_bounded(link,root)
            self.check(read_bounded(p,root))
            self.assertEqual(p.read_bytes(),raw)

    def test_coordinate_lists_require_complete_tokens(self):
        for malformed in ('0 0 320 240e', '0 0 320 240+', '0,,0,320,240',
                          '0 0 320 240,', ',0 0 320 240', '0 0 32.0.0 240'):
            with self.subTest(viewbox=malformed), self.assertRaises(ValueError):
                self.check(svg('<rect/>', f'viewBox="{malformed}"'))
        for malformed in ('0,0 20,20e', '0,,0 20,20', '0,0 20,20,', ',0 0 20 20',
                          '0 0 20 20-', '0 0 20.0.0 20'):
            with self.subTest(points=malformed), self.assertRaises(ValueError):
                self.check(svg(f'<polyline points="{malformed}"/>'))
        for valid in ('0 0 320 240', '-1.5,+2 3.2e2,2.4E+2', ' 0 , 0 , 320 , 240 '):
            self.check(svg('<rect/>', f'viewBox="{valid}"'))
        for valid in ('0,0 20,20', ' -1.5 +2 3.2e1,2.4E+1 ', '0 , 0 , 20 , 20'):
            self.check(svg(f'<polyline points="{valid}"/>'))

    def test_path_command_groups(self):
        for malformed in ('1 2', 'L 1 2', 'M 1', 'M 1 2 L 3', 'M 1 2 L',
                          'M 1 2 Z 3', 'M 1 2 L 3 4e', 'M 1 2 L 3,,4',
                          'M 1 2 C 1 2 3 4', 'M 1 2 A 3 4 0 2 0 5 6',
                          'M 1 2 A -3 4 0 1 0 5 6', 'M 1 2 A 3 4 0 1.0 0 5 6',
                          'M 1 2 Z' + 'Z'*8192):
            with self.subTest(path=malformed[:80]), self.assertRaises(ValueError):
                self.check(svg(f'<path d="{malformed}"/>'))
        for valid in ('M0,0L20,20Z', 'm -1.5 +2 3 4 h 5 v -6 z',
                      'M 1 2 C 1 2 3 4 5 6 S 7 8 9 10 Q 1 2 3 4 T 5 6',
                      'M 0 0 A 3 4 0 1 0 5 6 3 4 0 0 1 7 8',
                      'M 1e-3 2E+1 L 3 4 M 5 6 Z'):
            with self.subTest(path=valid):
                self.check(svg(f'<path d="{valid}"/>'))

    def test_shapes_reject_drawable_children(self):
        for shape in ('path', 'rect', 'circle', 'ellipse', 'line', 'polyline', 'polygon'):
            for child in ('<circle r="5"/>', '<g><rect/></g>'):
                with self.subTest(shape=shape, child=child), self.assertRaisesRegex(ValueError, 'shape children'):
                    self.check(svg(f'<{shape}>{child}</{shape}>'))

    def test_shapes_allow_descriptive_metadata_and_groups(self):
        for shape in ('path', 'rect', 'circle', 'ellipse', 'line', 'polyline', 'polygon'):
            with self.subTest(shape=shape):
                result = self.check(svg(f'<g><g><{shape}><title>Label</title><desc>Illustration</desc></{shape}></g></g>'))
                self.assertEqual(result['version'], '1.6.1')
                self.assertFalse(result['ready_to_publish'])
                self.assertFalse(result['render_tested'])

    def test_utf8_gate_precedes_xml_parser(self):
        plain = svg('<title>Illustration</title>')
        inputs = (plain, b'<!DOCTYPE svg [<!ENTITY label "fictional">]>'+svg('<title>&label;</title>'),
                  b'<?test benign?>'+plain)
        for encoding in ('utf-16-le', 'utf-16-be'):
            for raw in inputs:
                with self.subTest(encoding=encoding, prefix=raw[:20]), self.assertRaisesRegex(ValueError, 'UTF-8 SVG required'):
                    self.check(raw.decode('ascii').encode(encoding))
        self.check(b'\xef\xbb\xbf'+svg('<title>Illustration café</title>'))
        self.check(svg('<title>Illustration café</title>'))

    def test_utf8_gate_actual_cli(self):
        import json
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root/'illustration.svg'
            for raw, expected in ((svg('<rect/>').decode('ascii').encode('utf-16-le'), 2),
                                  (b'\xef\xbb\xbf'+svg('<title>Café</title>'), 0)):
                with self.subTest(expected=expected):
                    path.write_bytes(raw)
                    result = subprocess.run([sys.executable, 'tools/prn_svg_preflight.py', '--workspace', str(root),
                                             '--svg', str(path), '--rights-cleared'], capture_output=True, text=True, timeout=10)
                    self.assertEqual(result.returncode, expected)
                    self.assertFalse(json.loads(result.stdout)['ready_to_publish'])
                    self.assertEqual(path.read_bytes(), raw)
