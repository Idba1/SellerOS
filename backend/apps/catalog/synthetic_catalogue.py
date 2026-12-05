"""Deterministic, original assets and mappings for the Rupkotha demo catalogue.

The renderer intentionally creates simple vector-like illustrations rather than
downloading marketplace photography.  This keeps the demo redistributable and
repeatable while making each product family recognisable in the UI.
"""
from __future__ import annotations

from io import BytesIO
import re

from PIL import Image, ImageDraw


CATEGORY_BY_PRODUCT = {
    "Jamdani Saree": "Women's Fashion",
    "Cotton Saree": "Women's Fashion",
    "Printed Three Piece": "Traditional Clothing",
    "Embroidered Kurti": "Traditional Clothing",
    "Salwar Kameez": "Traditional Clothing",
    "Chiffon Hijab": "Women's Fashion",
    "Cotton Panjabi": "Men's Fashion",
    "Casual T-shirt": "Men's Fashion",
    "Women's Handbag": "Bags & Accessories",
    "Leather Wallet": "Bags & Accessories",
    "Fashion Earrings": "Jewelry",
    "Bangles": "Jewelry",
    "Sneakers": "Footwear",
    "Sandals": "Footwear",
    "Phone Cover": "Electronics Accessories",
    "Wireless Earbuds": "Electronics Accessories",
    "Kitchen Accessories": "Home & Lifestyle",
    "Aloe Vera Skincare Set": "Beauty & Skincare",
    "Eid Gift Box": "Gifts & Lifestyle",
    "Desk Organizer": "Home & Lifestyle",
}

_SUFFIX_RE = re.compile(r"^(?P<base>.+?)(?: (?P<variant>[2-4]))?$")


def base_product_name(name: str) -> str:
    """Return the seed family name, preserving names that do not have a suffix."""
    match = _SUFFIX_RE.match(name.strip())
    return match.group("base") if match else name.strip()


def category_for_product(name: str) -> str | None:
    return CATEGORY_BY_PRODUCT.get(base_product_name(name))


def family_index(name: str) -> int:
    match = _SUFFIX_RE.match(name.strip())
    if not match:
        return 0
    return max(0, int(match.group("variant") or 1) - 1)


def render_representative_png(name: str) -> tuple[bytes, int, int]:
    """Render a deterministic 960x640 original illustration for ``name``."""
    width, height = 960, 640
    variant = family_index(name)
    base = base_product_name(name)
    palettes = (
        ((32, 91, 133), (218, 239, 241), (248, 251, 252)),
        ((126, 78, 156), (239, 225, 247), (252, 249, 253)),
        ((24, 125, 104), (218, 242, 234), (249, 253, 251)),
        ((196, 108, 52), (250, 231, 213), (255, 251, 247)),
    )
    ink, accent, paper = palettes[variant % len(palettes)]
    image = Image.new("RGB", (width, height), paper)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((24, 24, width - 24, height - 24), radius=36, fill=accent, outline=ink, width=4)
    draw.ellipse((70, 70, 280, 280), fill=paper, outline=ink, width=3)
    draw.text((96, 170), "RUPKOTHA", fill=ink)

    # Each branch is an intentionally small, original icon for a product family.
    if base in {"Jamdani Saree", "Cotton Saree"}:
        draw.polygon([(355, 130), (700, 130), (805, 470), (260, 470)], fill=ink)
        for x in range(330, 760, 54):
            draw.line((x, 145, x + 75, 455), fill=accent, width=10)
        for y in range(185, 455, 54):
            draw.line((285, y, 775, y + 4), fill=paper, width=5)
    elif base in {"Printed Three Piece", "Embroidered Kurti", "Salwar Kameez", "Cotton Panjabi"}:
        draw.polygon([(475, 120), (585, 120), (690, 240), (640, 500), (320, 500), (270, 240), (375, 120)], fill=ink)
        draw.ellipse((500, 112, 560, 178), fill=paper)
        for y in range(235, 460, 48):
            draw.line((330, y, 680, y), fill=accent, width=8)
        draw.line((530, 180, 530, 490), fill=paper, width=5)
    elif base == "Chiffon Hijab":
        draw.arc((290, 120, 760, 540), 200, 500, fill=ink, width=48)
        draw.arc((330, 160, 800, 580), 200, 500, fill=paper, width=22)
        draw.ellipse((450, 245, 600, 395), fill=accent, outline=ink, width=5)
    elif base == "Casual T-shirt":
        draw.polygon([(380, 150), (470, 105), (490, 165), (550, 165), (570, 105), (660, 150), (770, 260), (680, 335), (640, 285), (640, 500), (330, 500), (330, 285), (290, 335), (200, 260)], fill=ink)
        draw.arc((490, 115, 550, 195), 0, 180, fill=paper, width=10)
    elif base == "Women's Handbag":
        draw.rounded_rectangle((350, 220, 680, 480), radius=38, fill=ink)
        draw.arc((420, 90, 610, 320), 180, 360, fill=ink, width=28)
        draw.rectangle((470, 310, 560, 350), fill=accent)
    elif base == "Leather Wallet":
        draw.rounded_rectangle((300, 190, 730, 470), radius=24, fill=ink)
        draw.line((520, 205, 520, 455), fill=accent, width=8)
        draw.rounded_rectangle((350, 265, 480, 345), radius=10, outline=paper, width=6)
    elif base in {"Fashion Earrings", "Bangles"}:
        for offset in (0, 115):
            draw.ellipse((350 + offset, 190, 485 + offset, 455), outline=ink, width=26)
            draw.ellipse((378 + offset, 218, 457 + offset, 427), outline=accent, width=12)
    elif base in {"Sneakers", "Sandals"}:
        draw.polygon([(275, 390), (410, 355), (610, 425), (760, 455), (760, 510), (250, 510)], fill=ink)
        draw.line((380, 350, 520, 440), fill=paper, width=12)
        draw.line((425, 330, 565, 420), fill=accent, width=10)
    elif base == "Phone Cover":
        draw.rounded_rectangle((390, 90, 610, 510), radius=34, fill=ink)
        draw.rounded_rectangle((420, 130, 580, 455), radius=18, fill=accent)
        draw.ellipse((445, 155, 500, 210), fill=paper)
    elif base == "Wireless Earbuds":
        for x in (390, 560):
            draw.ellipse((x, 180, x + 100, 330), fill=ink)
            draw.rounded_rectangle((x + 30, 290, x + 70, 440), radius=20, fill=ink)
        draw.rounded_rectangle((385, 420, 665, 500), radius=35, fill=accent, outline=ink, width=5)
    elif base == "Kitchen Accessories":
        draw.rectangle((360, 180, 680, 460), fill=ink)
        draw.line((420, 180, 420, 95), fill=ink, width=24)
        draw.line((620, 180, 620, 95), fill=ink, width=24)
        draw.arc((410, 65, 630, 260), 180, 360, fill=accent, width=15)
        draw.line((400, 330, 650, 330), fill=paper, width=8)
    elif base == "Aloe Vera Skincare Set":
        for x, top in ((360, 170), (490, 120), (620, 190)):
            draw.rounded_rectangle((x, top, x + 95, 470), radius=18, fill=ink)
            draw.rectangle((x + 15, top + 95, x + 80, top + 170), fill=accent)
            draw.text((x + 24, top + 115), "A", fill=paper)
    elif base == "Eid Gift Box":
        draw.polygon([(300, 235), (530, 150), (760, 235), (530, 325)], fill=ink)
        draw.polygon([(300, 235), (530, 325), (530, 510), (300, 420)], fill=accent)
        draw.polygon([(530, 325), (760, 235), (760, 420), (530, 510)], fill=paper)
        draw.line((530, 150, 530, 510), fill=paper, width=10)
    elif base == "Desk Organizer":
        draw.rectangle((300, 245, 700, 470), fill=ink)
        draw.rectangle((350, 150, 460, 245), fill=accent)
        draw.rectangle((495, 105, 605, 245), fill=accent)
        draw.rectangle((640, 185, 750, 245), fill=accent)
    else:
        draw.rounded_rectangle((300, 170, 700, 470), radius=30, fill=ink)

    draw.text((70, 555), f"Synthetic representative • {name}", fill=(22, 38, 58))
    output = BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue(), width, height
