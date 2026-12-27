"""Raster image magic-byte sniffing shared across mail, avatars, account pictures and image proxy."""

from __future__ import annotations


def sniff_raster(data: bytes, *, allow_avif: bool = False) -> str | None:
    """Return the MIME type of supported raster images by magic bytes, or None."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if allow_avif and data[4:8] == b"ftyp":
        head = data[8:64]
        if b"avif" in head or b"avis" in head:
            return "image/avif"
    return None
