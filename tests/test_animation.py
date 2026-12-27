"""Exercise the real template without a network connection or a QQ account."""

import importlib
import sys
import unittest
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageSequence

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent))
render_gif = importlib.import_module(f"{ROOT.name}.animation").render_gif


def portrait(size=(180, 320), color="blue"):
    buffer = BytesIO()
    Image.new("RGBA", size, color).save(buffer, "PNG")
    return buffer.getvalue()


class AnimationTest(unittest.TestCase):
    def test_oversized_portrait(self):
        with self.assertRaisesRegex(ValueError, "too large"):
            render_gif(portrait((2001, 2000)))

    def test_foot_and_rebound(self):
        widths = []
        with Image.open(BytesIO(render_gif(portrait()))) as gif:
            self.assertEqual((gif.size, gif.n_frames, gif.info["loop"]), ((366, 318), 6, 0))
            for i, frame in enumerate(ImageSequence.Iterator(gif)):
                self.assertEqual(frame.info["duration"], 30)
                rgb = frame.convert("RGB")
                self.assertEqual(rgb.getpixel((111, 238)), (0, 0, 255))
                widths.append(sum(rgb.getpixel((x, 238)) == (0, 0, 255) for x in range(220)))
                if i == 0:
                    self.assertLess(max(rgb.getpixel((110, 190))), 24)
                if i == 3:
                    self.assertEqual(rgb.getpixel((110, 190)), (0, 0, 255))
        self.assertTrue(widths[0] > widths[1] > widths[2] > widths[3])
        self.assertEqual(widths[4:], widths[2:0:-1])

    def test_transparent_portrait(self):
        with Image.open(BytesIO(render_gif(portrait(color=(255, 0, 0, 0))))) as gif:
            self.assertGreater(min(gif.convert("RGB").getpixel((111, 238))), 245)
