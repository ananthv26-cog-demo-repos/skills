"""Regression tests for Brandkit SVG sanitizing. Run: python3 -m unittest test_brandkit_svg"""

from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest import mock

import brandkit

HEAD = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
BENIGN = (
    HEAD
    + '<defs><linearGradient id="g"><stop offset="0" stop-color="#ff0000"/></linearGradient></defs>'
    + '<rect width="100" height="100" fill="#ffffff"/>'
    + '<path d="M10 10L90 90" fill="url(#g)" stroke="#112233" style="stroke-width:2"/>'
    + '<use href="#g"/></svg>'
)
ACTIVE = re.compile(r"<\s*[\w:]*script|\bon[a-z]+\s*=|javascript:", re.IGNORECASE)

MALICIOUS = {
    "img onerror": HEAD + '<img/src="x"/onerror="alert(1)"></svg>',
    "nested svg onload": HEAD + "<svg/onload=alert(1)></svg></svg>",
    "unquoted javascript href": HEAD + "<a href=javascript:alert(1)><rect/></a></svg>",
    "prefixed script": HEAD.replace("<svg ", '<svg xmlns:s="http://www.w3.org/2000/svg" ')
    + "<s:script>alert(1)</s:script></svg>",
    "quoted handler": HEAD + '<rect onclick="alert(1)"/></svg>',
    "xlink javascript": HEAD.replace("<svg ", '<svg xmlns:x="http://www.w3.org/1999/xlink" ')
    + '<use x:href="javascript:alert(1)"/></svg>',
    "foreignObject": HEAD + "<foreignObject><div/></foreignObject></svg>",
    "animate set href": HEAD + '<set attributeName="href" to="javascript:alert(1)"/></svg>',
    "external style url": HEAD + '<rect style="fill:url(https://evil.test/x)"/></svg>',
    "escaped style url": HEAD + '<rect style="fill:u\\72l(https://evil.test/x)"/></svg>',
    "style import": HEAD + '<style>@import "https://evil.test/x.css";</style></svg>',
    "doctype entity": '<!DOCTYPE svg [<!ENTITY x "y">]>' + HEAD + "<title>&x;</title></svg>",
    "html namespace script": HEAD
    + '<h:script xmlns:h="http://www.w3.org/1999/xhtml">alert(1)</h:script></svg>',
}


class SanitizeSvgTest(unittest.TestCase):
    def test_malicious_inputs_are_rejected_or_stripped(self) -> None:
        for label, svg in MALICIOUS.items():
            with self.subTest(label):
                try:
                    clean = brandkit.sanitize_svg(svg)
                except RuntimeError:
                    continue
                self.assertIsNone(ACTIVE.search(clean), clean)
                self.assertNotIn("evil.test", clean)

    def test_unknown_attributes_and_elements_are_dropped(self) -> None:
        clean = brandkit.sanitize_svg(
            HEAD.replace("<svg ", '<svg xmlns:i="urn:inkscape" i:version="1" ')
            + '<i:namedview/><metadata>x</metadata><rect data-x="1" width="1"/></svg>'
        )
        self.assertEqual(
            clean, f'<svg xmlns="{brandkit.SVG_NS}" viewBox="0 0 100 100"><rect width="1"/></svg>'
        )

    def test_benign_logo_survives_and_is_idempotent(self) -> None:
        clean = brandkit.sanitize_svg(BENIGN)
        self.assertIn('fill="url(#g)"', clean)
        self.assertIn('href="#g"', clean)
        self.assertIn('style="stroke-width:2"', clean)
        self.assertEqual(brandkit.sanitize_svg(clean), clean)
        attributes, body, viewbox = brandkit.validate_svg(BENIGN)
        self.assertEqual(viewbox, (0.0, 0.0, 100.0, 100.0))
        self.assertEqual(f"<svg{attributes}>{body}</svg>", clean)

    def test_malformed_and_missing_viewbox_rejected(self) -> None:
        for svg in (HEAD + "<rect>", '<svg xmlns="http://www.w3.org/2000/svg"></svg>', "<html/>"):
            with self.subTest(svg), self.assertRaises(RuntimeError):
                brandkit.sanitize_svg(svg)

    def test_stdlib_fallback_rejects_doctype(self) -> None:
        with mock.patch.object(brandkit, "DefusedXmlException", None), mock.patch.object(
            brandkit, "defused_fromstring", None
        ):
            with self.assertRaises(RuntimeError):
                brandkit.sanitize_svg(MALICIOUS["doctype entity"])
            self.assertEqual(brandkit.sanitize_svg(BENIGN), brandkit.sanitize_svg(BENIGN))


class ReviewBoardTest(unittest.TestCase):
    def review(self, logo: str) -> dict:
        return {
            "stage": "palette",
            "name": "Globex",
            "premise": "Palette draft",
            "keywords": ["calm"],
            "background_color": "#ffffff",
            "text_color": "#111111",
            "palette": [{"name": "Ink", "hex": "#111111"}, {"name": "Paper", "hex": "#f5f5f5"}],
            "logo_ideas": ["Mark", "Wordmark"],
            "logo_svg": logo,
        }

    def test_logo_is_embedded_as_data_image_with_csp(self) -> None:
        page = brandkit.build_review_html(self.review(BENIGN))
        self.assertIn("script-src 'none'", page)
        match = re.search(r'<img class="logo" alt="Selected logo" src="data:image/svg\+xml;base64,([^"]+)">', page)
        self.assertIsNotNone(match)
        self.assertEqual(base64.b64decode(match.group(1)).decode(), brandkit.sanitize_svg(BENIGN))
        self.assertNotIn("<svg", page)

    def test_preview_rejects_or_neutralizes_malicious_logo(self) -> None:
        for label, svg in MALICIOUS.items():
            with self.subTest(label), tempfile.TemporaryDirectory() as directory:
                source = Path(directory) / "input.json"
                source.write_text(json.dumps({"reviews": [self.review(svg)]}))
                args = argparse.Namespace(input=source, output_dir=Path(directory) / "out")
                try:
                    result = brandkit.run_preview(args)
                except RuntimeError:
                    continue
                page = Path(result["files"][0]["file"]).read_text()
                self.assertIsNone(ACTIVE.search(page))
                for encoded in re.findall(r"base64,([^\"]+)", page):
                    self.assertIsNone(ACTIVE.search(base64.b64decode(encoded).decode()))


if __name__ == "__main__":
    unittest.main()
