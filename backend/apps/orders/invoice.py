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


def build_invoice_pdf(data):
    """Build a small valid A4 PDF without external URLs or runtime packages."""
    rows = [
        data["store"]["name"],
        f"Invoice {data['invoice_number']}",
        f"Order {data['order']['id'][:8]} · {data['status']}",
        data["store"].get("business_contact_email", ""),
        data["store"].get("business_contact_phone", ""),
        "",
    ]
    if data["customer"]:
        rows.append(f"Customer: {data['customer']['name']}")
    rows += ["", "Items"]
    for item in data["items"]:
        variant = f" / {item['variant']}" if item["variant"] else ""
        rows.append(f"{item['name']}{variant}  x{item['quantity']}  BDT {item['line_total']}")
    rows += [
        "",
        f"Merchandise subtotal: BDT {data['totals']['merchandise_subtotal']}",
        f"Discount: BDT {data['totals']['discount']}",
        f"Delivery charge: BDT {data['totals']['customer_delivery_charge']}",
        f"Amount due: BDT {data['totals']['customer_payable']}",
    ]
    page_rows = [rows[index : index + 28] for index in range(0, len(rows), 28)] or [[]]
    streams = []
    for page in page_rows:
        commands = ["BT", "/F1 18 Tf", "72 780 Td"]
        for index, row in enumerate(page):
            if index:
                commands.append("0 -22 Td")
            commands.append(f"({_escape_pdf(row)}) Tj")
        commands.append("ET")
        streams.append("\n".join(commands).encode("latin-1", "replace"))
    page_object_start = 3
    content_object_start = page_object_start + len(page_rows)
    font_object = content_object_start + len(streams)
    kids = " ".join(f"{page_object_start + index} 0 R" for index in range(len(page_rows)))
    objects = [
        f"<< /Type /Catalog /Pages 2 0 R >>".encode("ascii"),
        f"<< /Type /Pages /Kids [{kids}] /Count {len(page_rows)} >>".encode("ascii"),
    ]
    objects.extend(
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 {font_object} 0 R >> >> /Contents {content_object_start + index} 0 R >>".encode("ascii")
        for index in range(len(page_rows))
    )
    objects.extend(
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream"
        for stream in streams
    )
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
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
