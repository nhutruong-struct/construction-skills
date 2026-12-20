"""A3 reference sheets for the print check. Rebuild with ReportLab, replay with Python alone."""
from base64 import b64decode, b64encode
from io import BytesIO
import json
from pathlib import Path
import re

SOURCE = Path(__file__).with_name("print-proofs.json")
MM = 72 / 25.4


def _name(sheet, revision, view, reference, scale, length):
    return f"{sheet}/{revision}/{view}/{reference}/{scale}/{length:g}"


def sheet_pdf(sheet_id="S-01", revision="R03", view_id="V-01", length_mm=60, reference_id="CHK-01", scale=50):
    """Return only one of the shipped, deterministic vector proofs."""
    name = _name(sheet_id, revision, view_id, reference_id, scale, length_mm)
    return b64decode(json.loads(SOURCE.read_bytes())[name], validate=True)


def measure_segment(payload, sheet_id, view_id, reference_id):
    """Read the marked vector from these fixtures only. Never infer a scale from scanned paper."""
    for value in (sheet_id, view_id, reference_id):
        if not re.fullmatch("[A-Za-z0-9-]+", value):
            raise ValueError("INVALID_PRINT_KEY")
    start = f"%CS-PROOF {sheet_id} {view_id} {reference_id}\n".encode()
    if len(payload) > 100000 or not payload.startswith(b"%PDF-") or payload.count(start) != 1:
        raise ValueError("EXPECTED_DEMO_VECTOR")
    # Both endpoints are in absolute PDF points, with no page scaling or rotation.
    permitted = json.loads(SOURCE.read_bytes()).values()
    if b64encode(payload).decode("ascii") not in permitted:
        raise ValueError("NOT_A_PUBLISHED_PROOF")
    command = payload.split(start, 1)[1].splitlines()[0]
    match = re.fullmatch(rb"n ([0-9.]+) ([0-9.]+) m ([0-9.]+) ([0-9.]+) l S", command)
    if not match or match[2] != match[4]:
        raise ValueError("INVALID_DIMENSION_SEGMENT")
    return round(abs(float(match[3]) - float(match[1])) / MM, 3)


def _draw(sheet, view, length):
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.colors import HexColor
    stream = BytesIO()
    pdf = Canvas(stream, pagesize=(420 * MM, 297 * MM), pageCompression=0, invariant=1)
    pdf.setTitle("DRAFT / " + sheet + " R03 / print scale check")
    pdf.setAuthor("Construction Skills")
    ink, teal, pale, muted = "#172d3a", "#087064", "#dae4e4", "#506572"

    def text(x, y, phrase, size=11, color=ink, bold=False):
        pdf.setFillColor(HexColor(color))
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        pdf.drawString(x * MM, y * MM, phrase)

    def line(x, y, x2, y2, color=muted, weight=.5):
        pdf.setStrokeColor(HexColor(color))
        pdf.setLineWidth(weight)
        pdf.line(x * MM, y * MM, x2 * MM, y2 * MM)

    def box(x, y, w, h, color=ink, weight=1, fill=None):
        pdf.setStrokeColor(HexColor(color))
        pdf.setLineWidth(weight)
        if fill:
            pdf.setFillColor(HexColor(fill))
        pdf.rect(x * MM, y * MM, w * MM, h * MM, fill=int(bool(fill)))

    box(12, 12, 396, 273, ink, 1.3)
    box(12, 260, 396, 25, ink, 1, ink)
    text(21, 275, "CONSTRUCTION  /  SKILLS     +     COORDINATION", 11, pale, True)
    text(21, 265, "Equipment bay   /   print calibration", 20, "#ffffff", True)
    text(319, 272, "DRAFT   /   NOT FOR CONSTRUCTION", 11, "#ffcd87", True)
    line(306, 50, 306, 260, ink, 1)
    line(12, 50, 408, 50, ink, 1)
    text(23, 243, "01    EQUIPMENT INTERFACE", 12, teal, True)
    text(23, 235, "Schematic plan    /    " + view + "    /    1 : 50", 11, muted)
    for x, tag in [(55,"A"), (155,"B"), (255,"C")]:
        pdf.setDash(7, 4)
        line(x, 71, x, 215, pale, .9)
        pdf.setDash()
        pdf.circle(x * MM, 219 * MM, 4 * MM)
        text(x - 1.3, 217.6, tag, 10, ink, True)
    for y in (93, 191):
        line(30, y, 283, y, pale, 1)
        for x in (55, 155, 255):
            box(x-4, y-4, 8, 8, ink, 1, pale)
            line(x-4, y-4, x+4, y+4)
            line(x+4, y-4, x-4, y+4)
    box(41, 131, 229, 16, muted, .9, "#f2f6f7")
    for x in (58, 78, 98, 210, 230, 250):
        line(x, 131, x, 147)
        line(x+1.3, 131, x+1.3, 147)
    x0 = 155 - length/2
    x1 = 155 + length/2
    box(x0, 123, length, 32, teal, 1.4, "#e3f4ef")
    for offset in (6, 12, 18):
        line(x0+offset, 125, x0+offset, 153, teal)
    pdf.setStrokeColor(HexColor(teal))
    pdf.circle((x1-13)*MM, 139*MM, 9*MM)
    line(x1-13, 130, x1-13, 148, teal)
    line(x1-22, 139, x1-4, 139, teal)
    text(139, 116, "EQ-02   /   SA2" if sheet == "S-03" else "EQ-01   /   SA1", 12, teal, True)
    for x in (x0, x1):
        line(x, 156, x, 175)
        line(x-1.8, 168.2, x+1.8, 171.8, ink, 1.1)
    pdf.setStrokeColor(HexColor(teal))
    pdf.setLineWidth(1.1)
    pdf.addLiteral(f"%CS-PROOF {sheet} {view} CHK-01")
    pdf.line(x0 * MM, 170 * MM, x1 * MM, 170 * MM)
    text(139, 174, "CHK-01   /   3 000", 12, teal, True)
    text(23, 60, "Diagram for print verification only. The marked segment is the sole measurement reference.", 10, muted)
    text(315, 243, "02    CONTROL RECORD", 12, teal, True)
    for idx, (caption, value) in enumerate([
        ("Reference", "CHK-01"), ("Model distance", "3 000 mm"), ("Viewport scale", "1 : 50"),
        ("Expected on paper", "60.0 mm"), ("Sample tolerance", "+/- 0.5 mm"), ("Print setting", "Actual size  /  100%")]):
        y = 223 - idx * 24
        text(315, y, caption.upper(), 9, muted, True)
        text(315, y-8, value, 14, ink, True)
        line(315, y-14, 399, y-14, pale, 1)
    text(315, 67, "Measure the vector endpoints.", 11, teal, True)
    text(315, 60, "Do not measure the screen image.", 10, muted)
    for x in (132,222,306,361):
        line(x,12,x,50)
    for x, caption, value in [(21,"PROJECT","DEMO  /  B"), (141,"SHEET",sheet), (231,"VIEW",view),
                              (315,"ISSUE","R03"), (370,"SIZE","A3")]:
        text(x,38,caption,9,muted,True)
        text(x,23,value,19,ink,True)
    pdf.showPage()
    pdf.save()
    return stream.getvalue()


def build():
    packets = {}
    for i in (1, 2, 3):
        sheet, view = f"S-{i:02}", f"V-{i:02}"
        for length in (57, 60):
            payload = _draw(sheet, view, length)
            key = _name(sheet, "R03", view, "CHK-01", 50, length)
            packets[key] = b64encode(payload).decode("ascii")
    if SOURCE.is_symlink():
        raise ValueError("INVALID_PRINT_FIXTURE_PATH")
    SOURCE.write_bytes(json.dumps(packets, indent=2).encode() + b"\n")


if __name__ == "__main__":
    build()
