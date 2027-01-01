from io import BytesIO
from pathlib import Path
from threading import Lock
from xml.sax.saxutils import escape
import re

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer

_FONT_LOCK = Lock()


def register_fonts():
    with _FONT_LOCK:
        if 'NexoraSans' in pdfmetrics.getRegisteredFontNames():
            return
        directory = Path(__file__).with_name('pdf_fonts')
        for name, file in [('NexoraSans', 'DejaVuSans.ttf'), ('NexoraBold', 'DejaVuSans-Bold.ttf'),
                           ('NexoraTamil', 'NotoSansTamil-Regular.ttf')]:
            pdfmetrics.registerFont(TTFont(name, str(directory / file)))


def text(value):
    # Embed a Tamil font for Tamil text, and escape user-supplied PDF markup.
    parts = re.split(r'([\u0b80-\u0bff]+)', str(value or ''))
    return ''.join(f'<font name="NexoraTamil">{escape(part)}</font>' if re.search(r'[\u0b80-\u0bff]', part)
                   else escape(part) for part in parts)


def build_invoice(sale):
    register_fonts()
    output = BytesIO()
    doc = SimpleDocTemplate(output, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm,
                            topMargin=18*mm, bottomMargin=20*mm, title=f'Invoice #{sale.pk}')
    ink, teal = colors.HexColor('#183340'), colors.HexColor('#087e83')
    body = ParagraphStyle('body', fontName='NexoraSans', fontSize=9, leading=14, textColor=ink, wordWrap='CJK')
    heading = ParagraphStyle('heading', parent=body, fontName='NexoraBold', fontSize=19, leading=25, textColor=teal)
    bold = ParagraphStyle('bold', parent=body, fontName='NexoraBold')
    right = ParagraphStyle('right', parent=body, alignment=TA_RIGHT)
    p = lambda value, style=body: Paragraph(text(value), style)
    money = lambda value: f'₹{value:,.2f}'
    business = sale.branch.business
    story = [p(business.name, heading), p(f'{sale.branch.name} · {sale.branch.city}')]
    if business.address: story.append(p(business.address))
    if business.email: story.append(p(business.email))
    if business.phone: story.append(p(business.phone))
    story += [Spacer(1, 8*mm), p(f'Invoice #{sale.pk}', heading),
              p(f'{sale.created_at:%d %b %Y} · {sale.customer.name if sale.customer else "Walk-in customer"}'), Spacer(1, 6*mm)]
    rows = [[p('Product', bold), p('Qty', right), p('Unit price', right), p('Amount', right)]]
    for item in sale.items.select_related('product').all():
        rows.append([p(item.product.name), p(item.quantity, right), p(money(item.unit_price), right), p(money(item.line_total), right)])
    table = Table(rows, colWidths=[73*mm, 17*mm, 40*mm, 44*mm], repeatRows=1, hAlign='LEFT')
    table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e1f1ed')),
        ('VALIGN',(0,0),(-1,-1),'TOP'), ('LINEBELOW',(0,0),(-1,0),1,teal),
        ('LINEBELOW',(0,1),(-1,-1),.3,colors.HexColor('#dbe7e6')),
        ('TOPPADDING',(0,0),(-1,-1),7), ('BOTTOMPADDING',(0,0),(-1,-1),7)]))
    story += [table, Spacer(1, 6*mm)]
    totals = [('Subtotal', money(sale.subtotal)), (f'Discount ({sale.discount_percent}%)', money(sale.discount_amount)),
              ('Loyalty discount', money(sale.loyalty_discount)), (f'Tax ({sale.tax_rate}%)', money(sale.tax_amount)),
              ('Total', money(sale.total_amount))]
    summary = Table([[p(k, bold if k == 'Total' else body), p(v, right)] for k,v in totals], colWidths=[48*mm, 40*mm], hAlign='RIGHT')
    summary.setStyle(TableStyle([('LINEABOVE',(0,-1),(-1,-1),1,teal), ('TOPPADDING',(0,0),(-1,-1),5)]))
    story.append(summary)
    def footer(canvas, document):
        canvas.setFont('NexoraSans', 8); canvas.setFillColor(ink)
        canvas.drawString(18*mm, 11*mm, 'NEXORA · Invoice')
        canvas.drawRightString(A4[0]-18*mm, 11*mm, f'Page {document.page}')
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return output.getvalue()
