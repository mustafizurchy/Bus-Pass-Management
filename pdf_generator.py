# =========================================
#  pdf_generator.py
#  Generates professional printable PDF
#  receipts for bus passes and tickets using
#  ReportLab with a modern card-based design.
# =========================================

import os
import io
import datetime
import qrcode
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm, mm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle,
    Paragraph, Spacer, HRFlowable, KeepTogether, Image
)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT


# ── Color palette ──────────────────────────
PRIMARY     = colors.HexColor("#0d6efd")
PRIMARY_DK  = colors.HexColor("#0a58ca")
DARK        = colors.HexColor("#212529")
LIGHT_BG    = colors.HexColor("#f8f9fa")
BORDER      = colors.HexColor("#dee2e6")
MUTED       = colors.HexColor("#6c757d")
SUCCESS     = colors.HexColor("#198754")
DANGER      = colors.HexColor("#dc3545")
WARNING     = colors.HexColor("#ffc107")
ACCENT      = colors.HexColor("#6f42c1")
WHITE       = colors.white
BLACK       = colors.black

PAGE_W = 17 * cm  # usable width inside margins


# ── Helpers ────────────────────────────────

def _format_date(date_str):
    """Convert 'YYYY-MM-DD' to 'dd-mm-yyyy' for display on PDFs."""
    try:
        return datetime.datetime.strptime(
            str(date_str)[:10], '%Y-%m-%d'
        ).strftime('%d-%m-%Y')
    except Exception:
        return str(date_str)


def _s(name, **kw):
    """Quick ParagraphStyle factory."""
    defaults = {"fontName": "Helvetica", "fontSize": 10, "textColor": DARK}
    defaults.update(kw)
    return ParagraphStyle(name, **defaults)


# ── Reusable layout blocks ─────────────────

def _build_header(doc_type, doc_code):
    """Blue branded header with document type and large code."""
    elements = []

    # ── Top banner ──
    banner_data = [[
        Paragraph("🚌  Bus System", _s("hdr_org",
            fontName="Helvetica-Bold", fontSize=20,
            textColor=WHITE, alignment=TA_LEFT)),
        Paragraph(doc_type, _s("hdr_type",
            fontName="Helvetica-Bold", fontSize=11,
            textColor=colors.HexColor("#cfe2ff"), alignment=TA_RIGHT)),
    ]]
    banner = Table(banner_data, colWidths=[10*cm, 7*cm])
    banner.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,-1), PRIMARY),
        ("TOPPADDING",    (0,0), (-1,-1), 14),
        ("BOTTOMPADDING", (0,0), (-1,-1), 14),
        ("LEFTPADDING",   (0,0), (-1,-1), 16),
        ("RIGHTPADDING",  (0,0), (-1,-1), 16),
        ("VALIGN",        (0,0), (-1,-1), "MIDDLE"),
    ]))
    elements.append(banner)

    # ── Sub-banner with org line ──
    sub_data = [[Paragraph(
        "Bus Pass &amp; Ticket Management System", _s("hdr_sub",
            fontName="Helvetica", fontSize=8,
            textColor=WHITE, alignment=TA_CENTER))]]
    sub = Table(sub_data, colWidths=[PAGE_W])
    sub.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,-1), PRIMARY_DK),
        ("TOPPADDING",    (0,0), (-1,-1), 4),
        ("BOTTOMPADDING", (0,0), (-1,-1), 4),
    ]))
    elements.append(sub)
    elements.append(Spacer(1, 0.5*cm))

    # ── Document code (large) ──
    elements.append(Paragraph(doc_code, _s("doc_code",
        fontName="Courier-Bold", fontSize=26,
        textColor=PRIMARY, alignment=TA_CENTER, spaceAfter=2)))
    elements.append(Paragraph(doc_type + " CODE", _s("code_label",
        fontSize=8, textColor=MUTED, alignment=TA_CENTER, spaceAfter=8)))

    return elements


def _build_status_badge(status):
    """Colored status badge centered on page."""
    color_map = {
        "Active":    SUCCESS,
        "Expired":   DANGER,
        "Revoked":   MUTED,
        "Used":      MUTED,
        "Cancelled": DANGER,
    }
    bg = color_map.get(status, MUTED)

    badge_data = [[Paragraph(
        "&nbsp; " + status.upper() + " &nbsp;",
        _s("badge", fontName="Helvetica-Bold", fontSize=10,
           textColor=WHITE, alignment=TA_CENTER))]]
    badge = Table(badge_data, colWidths=[5*cm])
    badge.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,-1), bg),
        ("TOPPADDING",    (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("ALIGN",         (0,0), (-1,-1), "CENTER"),
        ("ROUNDEDCORNERS", [4]),
    ]))
    # Wrap in full-width table to center
    wrap = Table([[badge]], colWidths=[PAGE_W])
    wrap.setStyle(TableStyle([("ALIGN", (0,0), (-1,-1), "CENTER")]))
    return wrap


def _build_section_title(title, icon=""):
    """Small bold section header with subtle left border."""
    txt = f"{icon}  {title}" if icon else title
    data = [[Paragraph(txt, _s("sec_title",
        fontName="Helvetica-Bold", fontSize=10,
        textColor=DARK, alignment=TA_LEFT))]]
    t = Table(data, colWidths=[PAGE_W])
    t.setStyle(TableStyle([
        ("LEFTPADDING",   (0,0), (-1,-1), 10),
        ("TOPPADDING",    (0,0), (-1,-1), 6),
        ("BOTTOMPADDING", (0,0), (-1,-1), 6),
        ("LINEBELOW",     (0,0), (-1,-1), 1.2, PRIMARY),
    ]))
    return t


def _build_detail_card(rows):
    """
    Professional two-column detail card with alternating row colours.
    rows = [("Label", "Value"), ...]
    """
    label_style = _s("lbl", fontName="Helvetica", fontSize=8.5,
                      textColor=MUTED, alignment=TA_LEFT)
    value_style = _s("val", fontName="Helvetica-Bold", fontSize=10.5,
                      textColor=DARK, alignment=TA_LEFT)

    data = []
    for label, value in rows:
        data.append([
            Paragraph(label.upper(), label_style),
            Paragraph(str(value),    value_style),
        ])

    t = Table(data, colWidths=[5*cm, 12*cm])
    style_cmds = [
        ("ROWBACKGROUNDS", (0,0), (-1,-1), [WHITE, LIGHT_BG]),
        ("TOPPADDING",     (0,0), (-1,-1), 7),
        ("BOTTOMPADDING",  (0,0), (-1,-1), 7),
        ("LEFTPADDING",    (0,0), (-1,-1), 12),
        ("RIGHTPADDING",   (0,0), (-1,-1), 12),
        ("GRID",           (0,0), (-1,-1), 0.5, BORDER),
        ("VALIGN",         (0,0), (-1,-1), "MIDDLE"),
        # Coloured left border on label column
        ("LINEBEFORE",     (0,0), (0,-1), 3, PRIMARY),
    ]
    t.setStyle(TableStyle(style_cmds))
    return t


def _build_qr_code(code):
    """Generate a QR code image from the given code string and return a ReportLab Image."""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=2,
    )
    qr.add_data(code)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#212529", back_color="white")

    # Save to an in-memory buffer
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    # Wrap in a centred table so it appears in the middle of the page
    qr_img = Image(buf, width=4.5*cm, height=4.5*cm)
    wrapper_data = [
        [qr_img],
        [Paragraph(code, _s("qr_code_label",
            fontName="Courier-Bold", fontSize=9,
            textColor=MUTED, alignment=TA_CENTER, spaceBefore=2))],
    ]
    wrapper = Table(wrapper_data, colWidths=[PAGE_W])
    wrapper.setStyle(TableStyle([
        ("ALIGN",         (0,0), (-1,-1), "CENTER"),
        ("TOPPADDING",    (0,0), (-1,-1), 2),
        ("BOTTOMPADDING", (0,0), (-1,-1), 2),
    ]))
    return wrapper


def _build_footer(doc_type):
    """Standard footer with timestamp and disclaimer."""
    now = datetime.datetime.now().strftime("%d-%m-%Y  %H:%M")
    footer_style = _s("ftr", fontSize=7, textColor=MUTED, alignment=TA_CENTER)

    elements = [
        HRFlowable(width="100%", thickness=0.5, color=BORDER, spaceAfter=6),
        Paragraph(
            f"This is a computer-generated {doc_type.lower()}. "
            f"No signature required.&nbsp;&nbsp;|&nbsp;&nbsp;"
            f"Bus System Bus Pass &amp; Ticket Management System"
            f"&nbsp;&nbsp;|&nbsp;&nbsp;Printed: {now}",
            footer_style
        ),
    ]
    return elements


# =========================================
#  GENERATE PASS PDF
# =========================================

def generate_pass_pdf(pass_data, save_dir=None):
    """
    Generate a professional PDF for a bus pass.

    pass_data dict keys:
        pass_code, commuter_name, commuter_mobile,
        pass_type, route, issue_date, expiry_date,
        fare_paid, payment_method, status

    Returns the saved file path.
    """
    if save_dir is None:
        save_dir = os.path.expanduser("~/Desktop")
    os.makedirs(save_dir, exist_ok=True)

    filename = f"Pass_{pass_data['pass_code']}_{datetime.date.today()}.pdf"
    filepath = os.path.join(save_dir, filename)

    doc = SimpleDocTemplate(
        filepath, pagesize=A4,
        leftMargin=2*cm, rightMargin=2*cm,
        topMargin=1.5*cm, bottomMargin=1.5*cm
    )

    story = []

    # ── Header ──
    story.extend(_build_header("BUS PASS", pass_data["pass_code"]))

    # ── Status ──
    status = pass_data.get("status", "Active")
    story.append(_build_status_badge(status))
    story.append(Spacer(1, 0.5*cm))

    # ── Validity period highlight ──
    issue_fmt  = _format_date(pass_data.get("issue_date", "—"))
    expiry_fmt = _format_date(pass_data.get("expiry_date", "—"))
    validity_data = [[
        Paragraph("VALID FROM", _s("vf_lbl",
            fontSize=8, textColor=MUTED, alignment=TA_CENTER)),
        Paragraph("", _s("vf_sp")),
        Paragraph("VALID UNTIL", _s("vu_lbl",
            fontSize=8, textColor=MUTED, alignment=TA_CENTER)),
    ], [
        Paragraph(issue_fmt, _s("vf_val",
            fontName="Helvetica-Bold", fontSize=14,
            textColor=SUCCESS, alignment=TA_CENTER)),
        Paragraph("→", _s("vf_arr",
            fontName="Helvetica-Bold", fontSize=18,
            textColor=PRIMARY, alignment=TA_CENTER)),
        Paragraph(expiry_fmt, _s("vu_val",
            fontName="Helvetica-Bold", fontSize=14,
            textColor=DANGER, alignment=TA_CENTER)),
    ]]
    validity = Table(validity_data, colWidths=[7*cm, 3*cm, 7*cm])
    validity.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,-1), LIGHT_BG),
        ("TOPPADDING",    (0,0), (-1,-1), 8),
        ("BOTTOMPADDING", (0,0), (-1,-1), 8),
        ("ALIGN",         (0,0), (-1,-1), "CENTER"),
        ("VALIGN",        (0,0), (-1,-1), "MIDDLE"),
        ("BOX",           (0,0), (-1,-1), 0.5, BORDER),
        ("ROUNDEDCORNERS", [6]),
    ]))
    story.append(validity)
    story.append(Spacer(1, 0.5*cm))

    # ── Details section ──
    story.append(_build_section_title("Pass Details", "📋"))
    story.append(Spacer(1, 0.2*cm))
    story.append(_build_detail_card([
        ("Commuter Name",   pass_data.get("commuter_name",  "—")),
        ("Mobile",          pass_data.get("commuter_mobile", "—")),
        ("Pass Type",       pass_data.get("pass_type",       "—")),
        ("Route",           pass_data.get("route",           "All Routes")),
        ("Fare Paid",       "Rs. " + str(pass_data.get("fare_paid", "—"))),
        ("Payment Method",  pass_data.get("payment_method",  "—")),
    ]))

    story.append(Spacer(1, 0.6*cm))

    # ── QR Code ──
    story.append(Paragraph("SCAN QR CODE", _s("qr_lbl",
        fontSize=7, textColor=MUTED, alignment=TA_CENTER, spaceAfter=4)))
    story.append(_build_qr_code(pass_data["pass_code"]))
    story.append(Spacer(1, 0.4*cm))

    # ── Footer ──
    story.extend(_build_footer("pass"))

    doc.build(story)
    return filepath


# =========================================
#  GENERATE TICKET PDF
# =========================================

def generate_ticket_pdf(ticket_data, save_dir=None):
    """
    Generate a professional PDF for a bus ticket.

    ticket_data dict keys:
        ticket_code, commuter_name, route_number, route_name,
        boarding_stop, destination_stop, ticket_type,
        passengers, fare_per_person, total_fare,
        travel_date, payment_method, status
    """
    if save_dir is None:
        save_dir = os.path.expanduser("~/Desktop")
    os.makedirs(save_dir, exist_ok=True)

    filename = f"Ticket_{ticket_data['ticket_code']}_{datetime.date.today()}.pdf"
    filepath = os.path.join(save_dir, filename)

    doc = SimpleDocTemplate(
        filepath, pagesize=A4,
        leftMargin=2*cm, rightMargin=2*cm,
        topMargin=1.5*cm, bottomMargin=1.5*cm
    )

    story = []

    # ── Header ──
    story.extend(_build_header("BUS TICKET", ticket_data["ticket_code"]))

    # ── Journey card — FROM → TO ──
    story.append(_build_section_title("Journey", "🗺"))
    story.append(Spacer(1, 0.2*cm))

    route_label = (ticket_data.get("route_number", "") + "  " +
                   ticket_data.get("route_name", ""))

    from_style = _s("jrn_from", fontName="Helvetica-Bold", fontSize=15,
                     textColor=DARK, alignment=TA_CENTER)
    to_style   = _s("jrn_to", fontName="Helvetica-Bold", fontSize=15,
                     textColor=DARK, alignment=TA_CENTER)
    arr_style  = _s("jrn_arr", fontName="Helvetica-Bold", fontSize=20,
                     textColor=WHITE, alignment=TA_CENTER)

    journey_data = [
        # Labels row
        [
            Paragraph("BOARDING", _s("jrn_lbl1",
                fontSize=8, textColor=MUTED, alignment=TA_CENTER)),
            Paragraph("", _s("jrn_sp")),
            Paragraph("DESTINATION", _s("jrn_lbl2",
                fontSize=8, textColor=MUTED, alignment=TA_CENTER)),
        ],
        # Values row
        [
            Paragraph(ticket_data.get("boarding_stop", "—"), from_style),
            Paragraph("→", arr_style),
            Paragraph(ticket_data.get("destination_stop", "—"), to_style),
        ],
    ]
    journey = Table(journey_data, colWidths=[6.5*cm, 4*cm, 6.5*cm])
    journey.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,-1), LIGHT_BG),
        ("BACKGROUND",    (1,1), (1,1),   PRIMARY),  # Arrow cell blue
        ("TOPPADDING",    (0,0), (-1,-1), 10),
        ("BOTTOMPADDING", (0,0), (-1,-1), 10),
        ("ALIGN",         (0,0), (-1,-1), "CENTER"),
        ("VALIGN",        (0,0), (-1,-1), "MIDDLE"),
        ("BOX",           (0,0), (-1,-1), 0.5, BORDER),
        ("LINEBEFORE",    (1,0), (1,-1),  0.5, BORDER),
        ("LINEAFTER",     (1,0), (1,-1),  0.5, BORDER),
        ("ROUNDEDCORNERS", [6]),
    ]))
    story.append(journey)

    # Route label
    story.append(Paragraph(route_label, _s("route_lbl",
        fontSize=9, textColor=MUTED, alignment=TA_CENTER,
        spaceBefore=4, spaceAfter=4)))

    # Travel date highlight
    travel_date_fmt = _format_date(str(ticket_data.get("travel_date", "—")))
    date_data = [[
        Paragraph("📅  TRAVEL DATE", _s("td_lbl",
            fontName="Helvetica-Bold", fontSize=9,
            textColor=WHITE, alignment=TA_LEFT)),
        Paragraph(travel_date_fmt, _s("td_val",
            fontName="Helvetica-Bold", fontSize=14,
            textColor=WHITE, alignment=TA_RIGHT)),
    ]]
    date_bar = Table(date_data, colWidths=[8*cm, 9*cm])
    date_bar.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,-1), PRIMARY),
        ("TOPPADDING",    (0,0), (-1,-1), 8),
        ("BOTTOMPADDING", (0,0), (-1,-1), 8),
        ("LEFTPADDING",   (0,0), (-1,-1), 14),
        ("RIGHTPADDING",  (0,0), (-1,-1), 14),
        ("VALIGN",        (0,0), (-1,-1), "MIDDLE"),
        ("ROUNDEDCORNERS", [4]),
    ]))
    story.append(date_bar)
    story.append(Spacer(1, 0.4*cm))

    # ── Ticket details ──
    story.append(_build_section_title("Ticket Details", "🎟"))
    story.append(Spacer(1, 0.2*cm))

    pax        = ticket_data.get("passengers", 1)
    fare_pp    = ticket_data.get("fare_per_person", 0)
    total_fare = ticket_data.get("total_fare", 0)
    fare_str   = (f"Rs.{total_fare}"
                  + (f"  ({pax} × Rs.{fare_pp})" if int(pax) > 1 else ""))

    story.append(_build_detail_card([
        ("Commuter",        ticket_data.get("commuter_name", "Walk-in")),
        ("Ticket Type",     ticket_data.get("ticket_type",   "Single")),
        ("Passengers",      str(pax)),
        ("Total Fare",      fare_str),
        ("Payment Method",  ticket_data.get("payment_method", "Cash")),
        ("Status",          ticket_data.get("status",         "Active")),
    ]))

    story.append(Spacer(1, 0.6*cm))

    # ── QR Code ──
    story.append(Paragraph("SCAN QR CODE", _s("qr_lbl2",
        fontSize=7, textColor=MUTED, alignment=TA_CENTER, spaceAfter=4)))
    story.append(_build_qr_code(ticket_data["ticket_code"]))
    story.append(Spacer(1, 0.4*cm))

    # ── Footer ──
    story.extend(_build_footer("ticket"))

    doc.build(story)
    return filepath
