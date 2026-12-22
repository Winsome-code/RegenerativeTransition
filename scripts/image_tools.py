"""Previews, thumbnails and GPS-free public copies. Originals are only ever read."""
import hashlib
import io
import shutil
from pathlib import Path

import piexif
from PIL import Image, ImageOps

EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _save_webp(img, dest, edge, max_kb):
    copy = img.copy()
    copy.thumbnail((edge, edge), Image.LANCZOS)
    for quality in (82, 74, 66, 58):
        buf = io.BytesIO()
        copy.save(buf, "WEBP", quality=quality, method=4)
        if buf.tell() <= max_kb * 1024:
            break
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(buf.getvalue())
    return copy.size


def make_previews(src, preview, thumb):
    """Returns (width, height) of the preview. No metadata is carried over."""
    with Image.open(src) as im:
        img = ImageOps.exif_transpose(im).convert("RGB")
    size = _save_webp(img, preview, 1200, 350)
    _save_webp(img, thumb, 400, 50)
    return size


def _strip_xmp(data):
    """Drop XMP segments from a JPEG (they can repeat the GPS position)."""
    out, i = bytearray(data[:2]), 2
    while i + 4 <= len(data) and data[i] == 0xFF and data[i + 1] != 0xDA:
        end = i + 2 + int.from_bytes(data[i + 2:i + 4], "big")
        segment = data[i:end]
        if not (data[i + 1] == 0xE1 and b"ns.adobe.com/x" in segment[:40]):
            out += segment
        i = end
    return bytes(out + data[i:])


def _strip_webp(data):
    """Remove EXIF and XMP chunks from a WebP file without re-encoding."""
    if data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        return data
    out, i = bytearray(), 12
    while i + 8 <= len(data):
        tag, size = data[i:i + 4], int.from_bytes(data[i + 4:i + 8], "little")
        end = i + 8 + size + (size & 1)
        chunk = bytearray(data[i:end])
        if tag in (b"EXIF", b"XMP "):
            i = end
            continue
        if tag == b"VP8X":
            chunk[8] &= ~0x0C  # clear the EXIF and XMP flags
        out += chunk
        i = end
    body = b"WEBP" + bytes(out)
    return b"RIFF" + len(body).to_bytes(4, "little") + body


def public_copy(src, dest):
    """Full-resolution copy without GPS data. JPEG pixels are not re-encoded."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if src.suffix.lower() == ".png":
        with Image.open(src) as im:
            im.load()
            clean = Image.new(im.mode, im.size)
            clean.paste(im)
            if im.mode == "P":
                clean.putpalette(im.getpalette())
            clean.save(dest, "PNG", icc_profile=im.info.get("icc_profile"))
        return
    if src.suffix.lower() == ".webp":
        dest.write_bytes(_strip_webp(src.read_bytes()))
        return
    shutil.copyfile(src, dest)
    dest.write_bytes(_strip_xmp(dest.read_bytes()))
    try:
        exif = piexif.load(str(dest))
        if exif.get("GPS"):
            exif["GPS"] = {}
            piexif.insert(piexif.dump(exif), str(dest))
    except Exception:
        # Unreadable EXIF: remove all of it rather than risk publishing a location.
        piexif.remove(str(dest))
