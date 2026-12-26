"""Draw one invoice as a one-page PDF in one of three layouts, in English or German."""

from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

WIDTH, HEIGHT = A4
LEFT, RIGHT = 56, WIDTH - 56
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

# English, German
TEXT = {
    "invoice": ("Invoice", "Rechnung"),
    "number": ("Invoice number", "Rechnungsnummer"),
    "date": ("Invoice date", "Rechnungsdatum"),
    "order": ("Purchase order", "Bestellnummer"),
    "description": ("Description", "Bezeichnung"),
    "quantity": ("Quantity", "Menge"),
    "unit_price": ("Unit price", "Einzelpreis"),
    "amount": ("Amount", "Betrag"),
    "net": ("Net amount", "Nettobetrag"),
    "vat": ("VAT 21%", "MwSt. 21 %"),
    "gross": ("Total amount", "Gesamtbetrag"),
    "currency": ("All amounts in EUR", "Alle Beträge in EUR"),
    "pay": ("Please pay to this account:", "Bitte überweisen Sie auf dieses Konto:"),
    "greeting": ("Thank you for your order. We invoice the following items:", "Vielen Dank für Ihren Auftrag. Wir berechnen folgende Positionen:"),
    "note": ("Synthetic invoice for a software test. Not a request for payment.", "Synthetische Rechnung für einen Softwaretest. Keine Zahlungsaufforderung."),
}


def format_number(value, language):
    text = f"{value:,}"
    return text.replace(",", ".") if language == 1 else text


def format_money(cents, language):
    return format_number(cents // 100, language) + ("," if language == 1 else ".") + f"{cents % 100:02d}"


def format_date(day, language):
    return f"{day:%d.%m.%Y}" if language == 1 else f"{day.day} {MONTHS[day.month - 1]} {day.year}"


def format_iban(iban):
    return " ".join(iban[start:start + 4] for start in range(0, len(iban), 4))


class Page:
    def __init__(self, path, invoice, vendor, buyer, language):
        # invariant leaves out the creation time, so the same invoice always gives the same file
        self.canvas = Canvas(str(path), pagesize=A4, invariant=1)
        self.canvas.setTitle(path.stem)
        self.invoice, self.vendor, self.buyer, self.language = invoice, vendor, buyer, language

    def text(self, key):
        return TEXT[key][self.language]

    def write(self, x, y, text, size=10, bold=False, align="left", color=black):
        self.canvas.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        self.canvas.setFillColor(color)
        {"left": self.canvas.drawString, "right": self.canvas.drawRightString}[align](x, y, text)

    def block(self, x, y, lines, **style):
        for number, line in enumerate(lines):
            self.write(x, y - 14 * number, line, **style)

    def rule(self, y, width=0.6):
        self.canvas.setLineWidth(width)
        self.canvas.setStrokeColor(black)
        self.canvas.line(LEFT, y, RIGHT, y)

    def facts(self):
        """Label and value of the header fields. A missing order number leaves no trace."""
        facts = [
            (self.text("number"), self.invoice["invoice_number"]),
            (self.text("date"), format_date(self.invoice["invoice_date"], self.language)),
        ]
        if self.invoice["order_number"]:
            facts.append((self.text("order"), self.invoice["order_number"]))
        return facts

    def table(self, y, row_height, header_color=None, lines_between=False):
        """The invoice lines. Returns the position below the last one."""
        columns = [(LEFT + 4, "description", "left"), (350, "quantity", "right"), (440, "unit_price", "right"), (RIGHT - 4, "amount", "right")]
        if header_color:
            self.canvas.setFillColor(header_color)
            self.canvas.rect(LEFT, y - 6, RIGHT - LEFT, 20, stroke=0, fill=1)
        for x, key, align in columns:
            self.write(x, y, self.text(key), bold=True, align=align, color=white if header_color else black)
        if not header_color:
            self.rule(y - 6)
        y -= row_height + 2
        for line in self.invoice["lines"]:
            self.write(columns[0][0], y, line["description"])
            self.write(columns[1][0], y, f"{format_number(line['quantity'], self.language)} {line['unit']}", align="right")
            self.write(columns[2][0], y, format_money(line["unit_price"], self.language), align="right")
            self.write(columns[3][0], y, format_money(line["amount"], self.language), align="right")
            if lines_between:
                self.rule(y - 6, 0.2)
            y -= row_height
        return y

    def totals(self, y, x):
        for key in ("net", "vat", "gross"):
            self.write(x, y, self.text(key), bold=key == "gross")
            self.write(RIGHT - 4, y, f"{format_money(self.invoice[key], self.language)} EUR", bold=key == "gross", align="right")
            y -= 17
        return y

    def finish(self):
        self.write(LEFT, 36, self.text("note"), size=8, color=HexColor("#666666"))
        self.canvas.save()

    def vendor_address(self):
        return [self.vendor["street"], self.vendor["city"]]


def classic(page):
    """Vendor on top, header fields on the right, table with a line under every row."""
    page.write(LEFT, HEIGHT - 70, page.vendor["name"], size=15, bold=True)
    page.block(LEFT, HEIGHT - 88, page.vendor_address(), size=9)
    page.block(LEFT, HEIGHT - 150, page.buyer)
    page.write(340, HEIGHT - 150, page.text("invoice"), size=18, bold=True)
    for number, (label, value) in enumerate(page.facts()):
        page.write(340, HEIGHT - 176 - 16 * number, label)
        page.write(RIGHT - 4, HEIGHT - 176 - 16 * number, value, align="right")
    y = page.table(HEIGHT - 270, 20, lines_between=True)
    y = page.totals(y - 14, 340)
    page.write(LEFT, y - 26, page.text("pay"))
    page.write(LEFT, y - 42, f"IBAN {format_iban(page.invoice['iban'])}", bold=True)


def banner(page):
    """Coloured band on top, header fields side by side, bank account at the bottom of the page."""
    color = HexColor("#1f4e5f")
    page.canvas.setFillColor(color)
    page.canvas.rect(0, HEIGHT - 80, WIDTH, 80, stroke=0, fill=1)
    page.write(LEFT, HEIGHT - 50, page.text("invoice").upper(), size=22, bold=True, color=white)
    page.write(RIGHT, HEIGHT - 48, page.vendor["name"], size=12, align="right", color=white)
    for number, (label, value) in enumerate(page.facts()):
        page.write(LEFT + 165 * number, HEIGHT - 112, label, size=8, color=HexColor("#555555"))
        page.write(LEFT + 165 * number, HEIGHT - 127, value, bold=True)
    page.block(LEFT, HEIGHT - 170, page.buyer)
    y = page.table(HEIGHT - 260, 18, header_color=color)
    page.rule(y + 6)
    page.totals(y - 12, 340)
    page.write(LEFT, 100, page.vendor["name"], size=9, bold=True)
    page.block(LEFT, 86, [", ".join(page.vendor_address()), f"IBAN: {format_iban(page.invoice['iban'])}"], size=9)


def letter(page):
    """Laid out like a letter: sender on the right, header fields in one line of text, plain table."""
    page.block(RIGHT, HEIGHT - 60, [page.vendor["name"], *page.vendor_address()], align="right")
    page.block(LEFT, HEIGHT - 130, page.buyer)
    page.write(LEFT, HEIGHT - 220, f"{page.text('invoice')} {page.invoice['invoice_number']}", size=14, bold=True)
    others = [f"{label}: {value}" for label, value in page.facts()[1:]]
    page.write(LEFT, HEIGHT - 240, "   |   ".join(others))
    page.write(LEFT, HEIGHT - 268, page.text("greeting"))
    y = page.table(HEIGHT - 300, 16)
    page.rule(y + 6)
    y = page.totals(y - 12, 340)
    page.write(LEFT, y - 16, page.text("currency"), size=9)
    page.write(LEFT, y - 40, f"{page.text('pay')} {format_iban(page.invoice['iban'])}")


LAYOUTS = [classic, banner, letter]


def draw(path, invoice, vendor, buyer, language, layout):
    page = Page(path, invoice, vendor, buyer, language)
    LAYOUTS[layout](page)
    page.finish()
