import base64
import io
import math

import pymupdf
from PIL import Image, ImageOps, UnidentifiedImageError


class VisionError(ValueError):
    pass


def preview(data, page=1):
    """Render one page or image into a bounded JPEG for the local vision model."""
    if not data or len(data) > 12_000_000:
        raise VisionError("Escolha um arquivo de até 12 MB.")
    pages = 1
    try:
        if data.startswith(b"%PDF-"):
            with pymupdf.open(stream=data, filetype="pdf") as doc:
                if doc.needs_pass:
                    raise VisionError("O PDF exige senha. Use uma cópia desbloqueada.")
                pages = len(doc)
                if not 1 <= page <= pages:
                    raise VisionError("Página fora do documento.")
                sheet = doc[page-1]
                longest = max(sheet.rect.width, sheet.rect.height)
                if not math.isfinite(longest) or longest <= 0:
                    raise VisionError("Tamanho de página inválido.")
                scale = min(2.5, 1600 / longest)
                pix = sheet.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csRGB, alpha=False)
                jpeg = pix.tobytes("jpeg", jpg_quality=88)
        else:
            with Image.open(io.BytesIO(data)) as src:
                if src.format not in ("JPEG","PNG","WEBP") or page != 1:
                    raise VisionError("Escolha uma imagem JPG, PNG, WebP ou um PDF.")
                if src.width * src.height > 24_000_000:
                    raise VisionError("A imagem excede 24 megapixels.")
                src.thumbnail((1600,1600))
                rgba = ImageOps.exif_transpose(src).convert("RGBA")
                image = Image.new("RGB", rgba.size, "white")
                image.paste(rgba, mask=rgba.getchannel("A"))
                out = io.BytesIO()
                image.save(out, format="JPEG", quality=88)
                jpeg = out.getvalue()
    except VisionError:
        raise
    except (OSError, ValueError, RuntimeError, Image.DecompressionBombError, UnidentifiedImageError) as exc:
        raise VisionError("Não consegui abrir o arquivo. Confira o formato e tente novamente.") from exc
    return {"image":base64.b64encode(jpeg).decode("ascii"), "page":page, "pages":pages}
