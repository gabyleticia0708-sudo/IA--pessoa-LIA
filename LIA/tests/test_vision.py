import base64
import io
import unittest
from PIL import Image
import pymupdf

from lia_vision import VisionError, preview


class VisionTest(unittest.TestCase):
    def test_transparent_png_resized(self):
        src = io.BytesIO()
        Image.new("RGBA", (2400, 300)).save(src, "PNG")
        result = preview(src.getvalue())
        with Image.open(io.BytesIO(base64.b64decode(result["image"]))) as image:
            self.assertEqual(image.size, (1600,200))
            self.assertEqual(image.getpixel((10,10)), (255,255,255))

    def test_page_selection(self):
        with pymupdf.open() as doc:
            for color in ((1,0,0),(0,0,1)):
                page = doc.new_page(width=100,height=100)
                page.draw_rect(page.rect,fill=color)
            data = doc.tobytes()
        result = preview(data,2)
        self.assertEqual((result["page"],result["pages"]), (2,2))
        with Image.open(io.BytesIO(base64.b64decode(result["image"]))) as image:
            self.assertGreater(image.getpixel((100,100))[2],240)
        with self.assertRaises(VisionError):
            preview(data,3)

    def test_invalid(self):
        for data in [b"",b"invalid",b"%PDF-broken",b"a"*12_000_001]:
            with self.assertRaises(VisionError):
                preview(data)
