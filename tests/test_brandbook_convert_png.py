import base64
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "higgsfield-brandkit" / "scripts"))

import build_brandbook  # noqa: E402

PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)
SVG_LOGO = (
    b'<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
    b'<rect width="10" height="10" fill="#123456"/></svg>'
)


class ConvertPngRejectsUntrustedFormats(unittest.TestCase):
    def assert_rejected(self, data: bytes) -> None:
        with mock.patch.object(build_brandbook.shutil, "which", return_value="/usr/bin/tool"), \
                mock.patch.object(build_brandbook.subprocess, "run") as run:
            with self.assertRaises(RuntimeError) as raised:
                build_brandbook.convert_png(data, 100, 100, "contain")
            run.assert_not_called()
        self.assertNotIn("unavailable", str(raised.exception))

    def test_padded_svg_with_image_element(self) -> None:
        self.assert_rejected(
            b'<?xml version="1.0"?>\n<!--' + b"A" * 2000 + b"-->\n"
            b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
            b'<image href="file:///etc/passwd" width="10" height="10"/></svg>'
        )

    def test_postscript(self) -> None:
        self.assert_rejected(b"%!PS-Adobe-3.0\n(/etc/passwd) (r) file\n")

    def test_mvg(self) -> None:
        self.assert_rejected(b"push graphic-context\nviewbox 0 0 10 10\nimage over 0,0 0,0 'text:/etc/passwd'\npop graphic-context\n")

    def test_xml_without_svg_root(self) -> None:
        self.assert_rejected(b'<?xml version="1.0"?>\n<msl><read filename="/etc/passwd"/></msl>')


class ConvertPngCommands(unittest.TestCase):
    def capture(self, data: bytes) -> list[list[str]]:
        commands: list[list[str]] = []

        def fake_run(command, **_kwargs):
            commands.append(command)
            if "--output" in command:
                output = command[command.index("--output") + 1]
            else:
                source = Path(command[3].split(":", 1)[1])
                self.assertTrue(source.is_file(), command)
                output = command[-1].split(":", 1)[1]
            Path(output).write_bytes(PNG_1X1)
            return subprocess.CompletedProcess(command, 0, b"")

        with mock.patch.object(build_brandbook.shutil, "which", return_value="/usr/bin/tool"), \
                mock.patch.object(build_brandbook.subprocess, "run", side_effect=fake_run):
            build_brandbook.convert_png(data, 100, 100, "contain")
        return commands

    def test_raster_uses_explicit_coder(self) -> None:
        for data, coder in (
            (PNG_1X1, "png"),
            (b"\xff\xd8\xff\xe0" + b"\0" * 16, "jpeg"),
            (b"RIFF\0\0\0\0WEBPVP8 ", "webp"),
        ):
            (command,) = self.capture(data)
            self.assertTrue(command[3].startswith(f"{coder}:"), command)
            self.assertTrue(command[-1].startswith("png:"), command)

    def test_svg_goes_through_rsvg_then_png_coder(self) -> None:
        rsvg, magick = self.capture(SVG_LOGO)
        self.assertTrue(rsvg[-1].endswith("input.svg"))
        intermediate = rsvg[rsvg.index("--output") + 1]
        self.assertEqual(magick[3], f"png:{intermediate}")


@unittest.skipUnless(shutil.which("magick") or shutil.which("convert"), "ImageMagick missing")
class ConvertPngImageMagick(unittest.TestCase):
    def test_png_converts(self) -> None:
        output = build_brandbook.convert_png(PNG_1X1, 20, 20, "contain")
        self.assertTrue(output.startswith(b"\x89PNG"))

    @unittest.skipUnless(shutil.which("rsvg-convert"), "rsvg-convert missing")
    def test_svg_converts(self) -> None:
        output = build_brandbook.convert_png(SVG_LOGO, 20, 20, "contain")
        self.assertTrue(output.startswith(b"\x89PNG"))


if __name__ == "__main__":
    unittest.main()
