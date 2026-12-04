"""Bounded, normalized image uploads for seller-owned branding."""
from __future__ import annotations

from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework import serializers

MAX_UPLOAD_BYTES = 2 * 1024 * 1024
MAX_DIMENSION = 2048
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}


def normalize_branding_image(upload) -> tuple[bytes, str]:
    """Validate actual image content and return metadata-free optimized PNG bytes."""

    if upload is None:
        raise serializers.ValidationError("Choose a JPEG, PNG, or WebP image.")
    if getattr(upload, "size", 0) > MAX_UPLOAD_BYTES:
        raise serializers.ValidationError("Images must be 2 MB or smaller.")
    try:
        raw = upload.read()
        image = Image.open(BytesIO(raw))
        image.verify()
        upload.seek(0)
        image = Image.open(upload)
    except (UnidentifiedImageError, OSError, ValueError):
        raise serializers.ValidationError("The uploaded file is not a valid image.") from None

    if image.format not in ALLOWED_FORMATS:
        raise serializers.ValidationError("Only JPEG, PNG, and WebP images are supported.")
    if max(image.size) > MAX_DIMENSION:
        raise serializers.ValidationError("Images must be no larger than 2048 by 2048 pixels.")

    image = ImageOps.exif_transpose(image)
    if image.mode not in ("RGB", "RGBA"):
        image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
    output = BytesIO()
    image.save(output, format="PNG", optimize=True)
    normalized = output.getvalue()
    if len(normalized) > MAX_UPLOAD_BYTES:
        raise serializers.ValidationError("The normalized image is larger than 2 MB.")
    return normalized, "image/png"
