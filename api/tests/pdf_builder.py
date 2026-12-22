"""Make small text PDFs, so tests do not depend on binary files."""

from collections.abc import Sequence


def build_pdf(pages: Sequence[Sequence[str]]) -> bytes:
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", ""]
    objects.append("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    page_ids = []
    for lines in pages:
        text = " ".join(f"({_escape(line)}) Tj 0 -16 Td" for line in lines)
        stream = f"BT /F1 11 Tf 72 720 Td {text} ET"
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
        objects.append(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {len(objects)} 0 R >>"
        )
        page_ids.append(len(objects))
    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    objects[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>"

    body = b"%PDF-1.4\n"
    offsets = []
    for number, content in enumerate(objects, start=1):
        offsets.append(len(body))
        body += f"{number} 0 obj\n{content}\nendobj\n".encode("latin-1")
    table = "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    size = len(objects) + 1
    body += (
        f"xref\n0 {size}\n0000000000 65535 f \n{table}"
        f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{len(body)}\n%%EOF"
    ).encode("latin-1")
    return body


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


SERVICES_AGREEMENT = [
    [
        "CONSULTING AGREEMENT",
        "This Agreement is made on 1 March 2024 between Northwind Labs and Harbor Studio.",
        "1. Services. Harbor Studio shall design and maintain the website of Northwind Labs.",
        "2. Fees. Northwind Labs shall pay $4,500 per month within thirty (30) days of invoice.",
    ],
    [
        "3. Term. This Agreement continues for twelve (12) months from its date.",
        "4. Termination. Either party may terminate this Agreement for any reason upon",
        "forty-five (45) days prior written notice to the other party.",
        "5. Governing Law. This Agreement is governed by the laws of the State of Oregon.",
    ],
]
