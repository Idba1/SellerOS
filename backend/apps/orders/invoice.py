"""Store-scoped invoice representations and a dependency-free A4 PDF writer."""
import base64
from decimal import Decimal


def invoice_number(order):
    return f"INV-{str(order.pk).replace('-', '')[:12].upper()}"


def merchandise_subtotal(order):
    return sum(
        (item.quantity * item.selling_price_snapshot for item in order.items.all()),
        Decimal("0.00"),
    )


def invoice_payload(order):
    subtotal = merchandise_subtotal(order)
    net_merchandise = subtotal - order.order_discount
    customer_charge = order.customer_delivery_charge or Decimal("0.00")
    payable = net_merchandise + customer_charge
    logo_data_url = None
    if order.store.logo_image and order.store.logo_image_mime_type:
        logo_data_url = f"data:{order.store.logo_image_mime_type};base64,{base64.b64encode(bytes(order.store.logo_image)).decode('ascii')}"
    return {
        "invoice_number": invoice_number(order),
        "issued_at": order.created_at,
        "currency_code": order.currency_code,
        "status": order.status,
        "store": {
            "name": order.store.name,
            "description": order.store.description,
            "business_contact_email": order.store.business_contact_email,
            "business_contact_phone": order.store.business_contact_phone,
            "logo_image_data_url": logo_data_url,
        },
        "customer": (
            {
                "name": order.customer.display_name,
                "email": order.customer.email,
                "phone": order.customer.phone,
            }
            if order.customer_id
            else None
        ),
        "order": {"id": str(order.pk), "channel": order.order_channel},
        "items": [
            {
                "name": item.product_name_snapshot,
                "variant": item.variant_name_snapshot,
                "quantity": item.quantity,
                "unit_price": f"{item.selling_price_snapshot:.2f}",
                "discount": f"{item.discount_allocation:.2f}",
                "line_total": f"{(item.quantity * item.selling_price_snapshot - item.discount_allocation):.2f}",
            }
            for item in order.items.all()
        ],
        "totals": {
            "merchandise_subtotal": f"{subtotal:.2f}",
            "discount": f"{order.order_discount:.2f}",
            "net_merchandise": f"{net_merchandise:.2f}",
            "customer_delivery_charge": f"{customer_charge:.2f}",
            "customer_payable": f"{payable:.2f}",
        },
    }


def _safe_text(value):
    return str(value).encode("latin-1", "replace").decode("latin-1")


def _escape_pdf(value):
    return _safe_text(value).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


PAGE_WIDTH = 595
PAGE_HEIGHT = 842
NAVY = (0.075, 0.16, 0.29)
BLUE = (0.10, 0.40, 0.56)
INK = (0.12, 0.16, 0.21)
MUTED = (0.36, 0.42, 0.49)
LIGHT = (0.95, 0.97, 0.98)
GRID = (0.82, 0.86, 0.89)
WHITE = (1.0, 1.0, 1.0)


def _money_text(value, currency):
    try:
        amount = Decimal(str(value)).quantize(Decimal("0.01"))
        return f"{currency} {amount:,.2f}"
    except (ArithmeticError, TypeError, ValueError):
        return f"{currency} {value}"


def _date_text(value):
    if hasattr(value, "strftime"):
        return value.strftime("%d %b %Y")
    return str(value)[:10]


def _status_text(value):
    return str(value).replace("_", " ").title()


def _wrap_text(value, width):
    words = _safe_text(value or "").split()
    lines = []
    current = ""
    for word in words or [""]:
        if current and len(current) + len(word) + 1 > width:
            lines.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    if current or not lines:
        lines.append(current)
    return lines


def _text(commands, x, y, value, size=9, color=INK, font="F1"):
    red, green, blue = color
    commands.extend([
        f"{red:.3f} {green:.3f} {blue:.3f} rg",
        "BT",
        f"/{font} {size} Tf {x:.2f} {y:.2f} Td ({_escape_pdf(value)}) Tj",
        "ET",
    ])


def _right_text(commands, right, y, value, size=9, color=INK, font="F1"):
    # Helvetica's average glyph width is close enough for compact invoice
    # alignment and keeps the writer dependency-free.
    width = len(_safe_text(value)) * size * 0.51
    _text(commands, right - width, y, value, size=size, color=color, font=font)


def _rect(commands, x, y, width, height, fill=None, stroke=None, line_width=1):
    if fill is not None:
        red, green, blue = fill
        commands.append(f"{red:.3f} {green:.3f} {blue:.3f} rg")
    if stroke is not None:
        red, green, blue = stroke
        commands.extend([f"{red:.3f} {green:.3f} {blue:.3f} RG", f"{line_width:.2f} w"])
    commands.append(f"{x:.2f} {y:.2f} {width:.2f} {height:.2f} re {'B' if fill is not None and stroke is not None else 'f' if fill is not None else 'S'}")


def _line(commands, x1, y1, x2, y2, color=GRID, line_width=0.7):
    red, green, blue = color
    commands.extend([
        f"{red:.3f} {green:.3f} {blue:.3f} RG",
        f"{line_width:.2f} w",
        f"{x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S",
    ])


def _draw_header(commands, data, page_number, page_count, continued=False):
    _rect(commands, 0, 742, PAGE_WIDTH, 100, fill=NAVY)
    _rect(commands, 0, 742, 12, 100, fill=BLUE)
    _text(commands, 45, 808, "SELLEROS", size=10, color=(0.72, 0.86, 0.92), font="F2")
    _text(commands, 45, 780, data["store"]["name"], size=21, color=WHITE, font="F2")
    _text(commands, 45, 758, "Seller workspace", size=8, color=(0.78, 0.84, 0.90))
    _text(commands, 390, 806, "INVOICE", size=22, color=WHITE, font="F2")
    _text(commands, 390, 783, data["invoice_number"], size=9, color=(0.84, 0.89, 0.94))
    _text(commands, 390, 766, f"Issued {_date_text(data['issued_at'])}", size=8, color=(0.84, 0.89, 0.94))
    _text(commands, 390, 751, _status_text(data["status"]), size=8, color=(0.72, 0.86, 0.92), font="F2")
    if continued:
        _right_text(commands, 550, 726, f"Page {page_number} of {page_count} · Continued", size=8, color=MUTED)


def _draw_bill_to(commands, data):
    _text(commands, 45, 712, "FROM", size=8, color=BLUE, font="F2")
    _text(commands, 45, 694, data["store"]["name"], size=11, color=INK, font="F2")
    description = data["store"].get("description") or "SellerOS business workspace"
    lines = _wrap_text(description, 38)[:2]
    for index, line in enumerate(lines):
        _text(commands, 45, 678 - index * 12, line, size=8, color=MUTED)
    contact = " · ".join(filter(None, [data["store"].get("business_contact_email"), data["store"].get("business_contact_phone")]))
    if contact:
        _text(commands, 45, 649, contact, size=8, color=MUTED)

    _text(commands, 320, 712, "BILL TO", size=8, color=BLUE, font="F2")
    customer = data.get("customer")
    if customer:
        _text(commands, 320, 694, customer.get("name") or "Customer", size=11, color=INK, font="F2")
        customer_contact = " · ".join(filter(None, [customer.get("email"), customer.get("phone")]))
        if customer_contact:
            _text(commands, 320, 678, customer_contact, size=8, color=MUTED)
    else:
        _text(commands, 320, 694, "Guest customer", size=11, color=INK, font="F2")
    _text(commands, 320, 649, f"Order {data['order']['id'][:8].upper()} · {_status_text(data['order']['channel'])}", size=8, color=MUTED)
    _line(commands, 45, 632, 550, 632, color=GRID)


def _draw_table_header(commands, y, currency):
    _rect(commands, 45, y - 22, 505, 24, fill=NAVY)
    _text(commands, 55, y - 14, "DESCRIPTION", size=7, color=WHITE, font="F2")
    _right_text(commands, 380, y - 14, "QTY", size=7, color=WHITE, font="F2")
    _right_text(commands, 445, y - 14, f"UNIT ({currency})", size=7, color=WHITE, font="F2")
    _right_text(commands, 500, y - 14, "DISCOUNT", size=7, color=WHITE, font="F2")
    _right_text(commands, 540, y - 14, "AMOUNT", size=7, color=WHITE, font="F2")


def _item_height(item):
    description = item["name"] + (f" / {item['variant']}" if item.get("variant") else "")
    return max(26, 12 * len(_wrap_text(description, 40)) + 10)


def _draw_items(commands, items, y, currency):
    for index, item in enumerate(items):
        description = item["name"] + (f" / {item['variant']}" if item.get("variant") else "")
        lines = _wrap_text(description, 40)
        height = _item_height(item)
        if index % 2 == 0:
            _rect(commands, 45, y - height, 505, height, fill=LIGHT)
        baseline = y - 16
        for line_index, line in enumerate(lines[:3]):
            _text(commands, 55, baseline - line_index * 12, line, size=8, color=INK)
        _right_text(commands, 380, y - height / 2 + 3, str(item["quantity"]), size=8, color=INK)
        _right_text(commands, 445, y - height / 2 + 3, _money_text(item["unit_price"], currency).replace(f"{currency} ", ""), size=8, color=INK)
        _right_text(commands, 500, y - height / 2 + 3, _money_text(item["discount"], currency).replace(f"{currency} ", ""), size=8, color=INK)
        _right_text(commands, 540, y - height / 2 + 3, _money_text(item["line_total"], currency).replace(f"{currency} ", ""), size=8, color=INK, font="F2")
        _line(commands, 45, y - height, 550, y - height, color=GRID, line_width=0.45)
        y -= height
    return y


def _draw_totals(commands, data, y, currency):
    top = max(y - 16, 230)
    _line(commands, 350, top + 8, 550, top + 8, color=GRID)
    values = [
        ("Merchandise subtotal", data["totals"]["merchandise_subtotal"]),
        ("Discount", data["totals"]["discount"]),
        ("Delivery charge", data["totals"]["customer_delivery_charge"]),
    ]
    for index, (label, value) in enumerate(values):
        row_y = top - 12 - index * 18
        _text(commands, 350, row_y, label, size=8, color=MUTED)
        _right_text(commands, 540, row_y, _money_text(value, currency), size=8, color=INK)
    amount_y = top - 72
    _rect(commands, 345, amount_y - 12, 205, 30, fill=NAVY)
    _text(commands, 358, amount_y - 1, "AMOUNT DUE", size=9, color=WHITE, font="F2")
    _right_text(commands, 540, amount_y - 1, _money_text(data["totals"]["customer_payable"], currency), size=11, color=WHITE, font="F2")
    _text(commands, 45, amount_y - 5, "Payment status", size=8, color=BLUE, font="F2")
    _text(commands, 45, amount_y - 21, _status_text(data["status"]), size=9, color=INK)
    _text(commands, 45, amount_y - 45, "This invoice reflects the immutable customer-facing order snapshot.", size=8, color=MUTED)
    _text(commands, 45, amount_y - 59, "Seller costs and internal notes are excluded.", size=8, color=MUTED)


def _draw_footer(commands, data, page_number, page_count):
    _line(commands, 45, 58, 550, 58, color=GRID)
    _text(commands, 45, 42, f"Thank you for shopping with {data['store']['name']}.", size=8, color=MUTED)
    _right_text(commands, 550, 42, f"Page {page_number} of {page_count}", size=8, color=MUTED)


def build_invoice_pdf(data):
    """Build a professional, dependency-free A4 invoice PDF."""
    currency = data.get("currency_code") or "BDT"
    items = list(data.get("items") or [])
    if not items:
        items = [{"name": "No items recorded", "variant": None, "quantity": 0, "unit_price": "0.00", "discount": "0.00", "line_total": "0.00"}]

    chunks = []
    current = []
    used = 0
    for item in items:
        height = _item_height(item)
        limit = 240 if not chunks else 390
        if current and used + height > limit:
            chunks.append(current)
            current, used = [], 0
        current.append(item)
        used += height
    if current or not chunks:
        chunks.append(current)

    streams = []
    page_count = len(chunks)
    for page_index, chunk in enumerate(chunks):
        commands = []
        _draw_header(commands, data, page_index + 1, page_count, continued=page_index > 0)
        if page_index == 0:
            _draw_bill_to(commands, data)
            table_y = 608
        else:
            table_y = 700
        _draw_table_header(commands, table_y, currency)
        row_y = _draw_items(commands, chunk, table_y - 28, currency)
        if page_index == page_count - 1:
            _draw_totals(commands, data, row_y, currency)
        else:
            _right_text(commands, 550, 125, "Continued on next page", size=8, color=MUTED)
        _draw_footer(commands, data, page_index + 1, page_count)
        streams.append("\n".join(commands).encode("latin-1", "replace"))

    page_object_start = 3
    content_object_start = page_object_start + len(streams)
    regular_font_object = content_object_start + len(streams)
    bold_font_object = regular_font_object + 1
    kids = " ".join(f"{page_object_start + index} 0 R" for index in range(len(streams)))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(streams)} >>".encode("ascii"),
    ]
    objects.extend(
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 {regular_font_object} 0 R /F2 {bold_font_object} 0 R >> >> /Contents {content_object_start + index} 0 R >>".encode("ascii")
        for index in range(len(streams))
    )
    objects.extend(
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream"
        for stream in streams
    )
    objects.extend([
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>",
    ])
    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode("ascii"))
        output.extend(obj)
        output.extend(b"\nendobj\n")
    xref_offset = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode("ascii")
    )
    return bytes(output)
