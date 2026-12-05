"""Strict, deterministic product-image normalization."""
from __future__ import annotations

import hashlib
from io import BytesIO

from django.core.exceptions import ValidationError
from PIL import Image, ImageOps

MAX_SOURCE_BYTES = 2 * 1024 * 1024
MAX_DIMENSION = 2048
MAX_STORED_BYTES = 2 * 1024 * 1024
ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}


def normalize_product_image(upload):
    if upload is None:
        raise ValidationError("An image file is required.")
    if getattr(upload, "size", 0) <= 0 or upload.size > MAX_SOURCE_BYTES:
        raise ValidationError("Images must be between 1 byte and 2 MB.")
    if (getattr(upload, "content_type", "") or "").lower() not in ALLOWED_MIME_TYPES:
        raise ValidationError("Use a JPEG, PNG, or WebP image.")
    try:
        raw = upload.read()
        with Image.open(BytesIO(raw)) as source:
            source.verify()
        with Image.open(BytesIO(raw)) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
    except Exception as exc:
        raise ValidationError("The uploaded file is not a valid image.") from exc
    if image.width > MAX_DIMENSION or image.height > MAX_DIMENSION:
        raise ValidationError("Images must be 2048 pixels or smaller on each side.")
    output = BytesIO()
    image.save(output, format="WEBP", quality=88, method=6)
    data = output.getvalue()
    if len(data) > MAX_STORED_BYTES:
        raise ValidationError("The normalized image is larger than 2 MB.")
    return {"image": data, "mime_type": "image/webp", "size_bytes": len(data), "width": image.width, "height": image.height, "content_hash": hashlib.sha256(data).hexdigest()}
