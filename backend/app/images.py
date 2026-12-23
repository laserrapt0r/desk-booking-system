"""Hochgeladene Bilder (Logo, eigene Objektarten): aus ihren Pixeln neu aufbauen."""
import hashlib
from io import BytesIO
from threading import BoundedSemaphore

from PIL import Image, ImageOps

from .i18n import tr

FORMATS = ("PNG", "JPEG", "WEBP", "GIF")
MAX_PIXELS = 16_000_000
MAX_JPEG_SCANS = 100  # übliche progressive JPEGs haben um 10; jeder Scan kostet einen Durchgang über alle Pixel
_busy = BoundedSemaphore(2)  # Umrechnen kostet je Bild bis zu 250 MB Arbeitsspeicher


class TooManyPixels(ValueError):
    def __init__(self) -> None:
        super().__init__(tr("Das Bild hat zu viele Bildpunkte (höchstens 16 Megapixel)."))


def _png(image: Image.Image) -> bytes:
    """PNG; mit höchstens 256 Farben als Palette. Dadurch bleibt ein schon verkleinertes Bild
    beim erneuten Umrechnen (Import) gleich groß."""
    colors = image.getcolors(256)
    if colors:
        index = {color: i for i, color in enumerate(sorted(color for _, color in colors))}
        indexed = Image.new("P", image.size)
        indexed.putdata([index[pixel] for pixel in image.get_flattened_data()])
        indexed.putpalette(bytes(value for color in index for value in color), "RGBA")
        image = indexed
    out = BytesIO()
    image.save(out, "PNG", optimize=True)
    return out.getvalue()


def _reduced(image: Image.Image) -> bytes:
    return _png(image.quantize(256, method=Image.Quantize.FASTOCTREE).convert("RGBA"))


def _pixels(source: Image.Image) -> Image.Image:
    image = ImageOps.exif_transpose(source)
    if image.mode.startswith("I"):  # 16 Bit je Bildpunkt: convert() würde abschneiden statt umrechnen
        transparent = image.info.get("transparency")
        image = image.convert("I").point(lambda value: value * (1 / 256)).convert("L")
        if isinstance(transparent, int):
            image.info["transparency"] = transparent // 256
    return image.convert("RGBA")


def rebuild(data: bytes, size: tuple[int, int], max_bytes: int | None = None) -> bytes:
    """Liefert ein neues PNG, das nur die Bildpunkte übernimmt: Metadaten, angehängte Daten und
    alles andere der hochgeladenen Datei gehen verloren. ValueError, wenn es kein Bild ist."""
    with _busy:
        return _rebuild(data, size, max_bytes)


def _rebuild(data: bytes, size: tuple[int, int], max_bytes: int | None) -> bytes:
    unreadable = tr("Die Datei ist kein lesbares Bild (PNG, JPEG, GIF oder WebP).")
    if data[:2] == b"\xff\xd8" and data.count(b"\xff\xda") > MAX_JPEG_SCANS:
        raise ValueError(unreadable)
    try:
        with Image.open(BytesIO(data), formats=FORMATS) as source:
            if source.width * source.height > MAX_PIXELS:  # vor dem Entpacken prüfen
                raise TooManyPixels
            pixels = _pixels(source)
    except Image.DecompressionBombError as exc:
        raise TooManyPixels from exc
    except TooManyPixels:
        raise
    except Exception as exc:  # noqa: BLE001 - Pillow meldet kaputte Dateien mit vielen Fehlerarten
        raise ValueError(unreadable) from exc
    pixels.thumbnail(size, Image.Resampling.LANCZOS)
    clean = Image.new("RGBA", pixels.size)
    clean.paste(pixels)
    result = _png(clean)
    if max_bytes and len(result) > max_bytes:  # Fotos: mit 256 Farben ein Bruchteil der Größe
        result = _reduced(clean)
    while max_bytes and len(result) > max_bytes:
        clean.thumbnail((clean.width * 3 // 4, clean.height * 3 // 4), Image.Resampling.LANCZOS)
        result = _reduced(clean)
    return result


def fingerprint(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]
