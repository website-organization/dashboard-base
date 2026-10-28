from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

import reportlab
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def render_invoice(data):
    fonts = Path(reportlab.__file__).parent / "fonts"
    if "Invoice" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("Invoice", str(fonts / "Vera.ttf")))
        pdfmetrics.registerFont(TTFont("InvoiceBold", str(fonts / "VeraBd.ttf")))
        pdfmetrics.registerFontFamily("Invoice", normal="Invoice", bold="InvoiceBold", italic="Invoice", boldItalic="InvoiceBold")
    ink, green = colors.HexColor("#172b36"), colors.HexColor("#155844")
    normal = ParagraphStyle("body", fontName="Invoice", fontSize=10, leading=14, textColor=ink, spaceAfter=6)
    heading = ParagraphStyle("heading", parent=normal, fontName="InvoiceBold", fontSize=20, leading=25, spaceAfter=12)
    small = ParagraphStyle("small", parent=normal, fontSize=8, leading=12)
    right = ParagraphStyle("right", parent=normal, alignment=TA_RIGHT)
    address_style = ParagraphStyle("address", parent=normal, spaceAfter=0)

    def paragraph(value, style=normal):
        return Paragraph(escape(str(value)).replace("\n", "<br/>"), style)

    def amount(value):
        return f"{value.replace('.', ',')} EUR"

    def address(value):
        parts = [value["company_name"], value["street"], value["postal_code"] + " " + value["city"], value["country_code"]]
        return [paragraph(part.strip(), address_style) for part in parts]

    def footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#d2ded9"))
        canvas.line(20 * mm, 18 * mm, 190 * mm, 18 * mm)
        canvas.setFont("Invoice", 8)
        canvas.setFillColor(ink)
        canvas.drawString(20 * mm, 12 * mm, data["reference"])
        canvas.drawRightString(190 * mm, 12 * mm, f"Seite {document.page}")
        canvas.restoreState()

    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=25 * mm,
        title=data["reference"],
        author=data["seller"]["company_name"],
    )
    story = [paragraph(data["seller"]["company_name"], heading), HRFlowable(width="100%", thickness=2, color=green), Spacer(1, 9 * mm)]
    story += [
        paragraph("Vorauszahlungsrechnung", heading),
        paragraph(f"Rechnungsnummer: {data['reference']}"),
        paragraph(f"Ausgestellt: {data['issued_on']}"),
    ]
    addresses = Table(
        [
            [paragraph("RECHNUNGSEMPFÄNGER", small), paragraph("RECHNUNGSSTELLER", small)],
            [address(data["buyer"]), address(data["seller"])],
        ],
        colWidths=[85 * mm, 85 * mm],
        hAlign="LEFT",
    )
    addresses.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    story += [Spacer(1, 5 * mm), addresses, Spacer(1, 8 * mm)]
    rows = [
        [paragraph("Leistung"), paragraph("Menge"), paragraph("Betrag", right)],
        [paragraph("Einrichtung Ihrer Website, einmalig"), paragraph("1"), paragraph(amount(data["setup_amount"]), right)],
        [paragraph("Hosting und Betrieb für das erste Jahr"), paragraph("1"), paragraph(amount(data["annual_amount"]), right)],
    ]
    positions = Table(rows, colWidths=[110 * mm, 20 * mm, 40 * mm], repeatRows=1, hAlign="LEFT")
    positions.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#edf4f1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, -1), (-1, -1), 0.5, colors.HexColor("#d2ded9")),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    totals = Table(
        [
            [paragraph("Nettobetrag"), paragraph(amount(data["net_amount"]), right)],
            [paragraph(f"Umsatzsteuer ({data['tax_rate']} %)"), paragraph(amount(data["tax_amount"]), right)],
            [paragraph("Gesamtbetrag"), paragraph(amount(data["gross_amount"]), right)],
        ],
        colWidths=[120 * mm, 50 * mm],
        hAlign="LEFT",
    )
    totals.setStyle(TableStyle([("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#edf4f1")), ("TOPPADDING", (0, 0), (-1, -1), 6)]))
    story += [positions, Spacer(1, 5 * mm), totals, Spacer(1, 5 * mm)]
    if data["seller"]["tax_exemption"]:
        story.append(paragraph(data["seller"]["tax_exemption"]))
    story += [paragraph("Die Positionsbeträge sind Endpreise; eine gegebenenfalls enthaltene Umsatzsteuer ist oben ausgewiesen.", small)]
    story += [
        paragraph(
            "Vorauszahlung für Einrichtung und das erste Betriebsjahr. Leistungsbeginn ist die Freischaltung nach Zahlung und DNS-/HTTPS-Prüfung."
        )
    ]
    if data.get("offer_settings") and data["offer_settings"].get("service_scope"):
        story += [paragraph(data["offer_settings"]["service_scope"], small), paragraph("Vertragsfassung: " + data["terms_version"], small)]
    payment = [paragraph(data["seller"]["payment_terms"])]
    if data["due_on"]:
        payment.insert(0, paragraph(f"Zahlbar bis: {data['due_on']}"))
    payment += [paragraph(f"Empfänger: {data['seller']['company_name']}"), paragraph(f"IBAN: {data['seller']['iban']}")]
    if data["seller"]["bic"]:
        payment.append(paragraph(f"BIC: {data['seller']['bic']}"))
    payment += [paragraph(f"Verwendungszweck: {data['reference']}"), Spacer(1, 3 * mm)]
    payment += [paragraph(f"Steuernummer / USt-IdNr.: {data['seller']['tax_id']}", small), paragraph(data["seller"]["email"], small)]
    story.append(KeepTogether(payment))
    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return output.getvalue()
