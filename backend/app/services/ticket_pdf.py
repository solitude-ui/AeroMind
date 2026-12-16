"""Generate a PDF flight ticket from real booking data using fpdf2."""

from datetime import datetime
from io import BytesIO

from fpdf import FPDF

TEAL = (15, 107, 93)
TEAL_LIGHT = (230, 242, 240)
SLATE_900 = (15, 23, 42)
SLATE_500 = (100, 116, 139)
SLATE_200 = (226, 232, 240)
BG = (248, 250, 252)


def _safe(value) -> str:
    """Core PDF fonts are Latin-1; replace unsupported symbols."""
    text = "" if value is None else str(value)
    replacements = {
        "\u20b9": "INR ",
        "\u20ac": "EUR ",
        "\u00a3": "GBP ",
        "\u2192": ">",
        "\u2013": "-",
        "\u2014": "-",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u00b7": "-",
        "\u2022": "-",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text.encode("latin-1", "replace").decode("latin-1")


class TicketPDF(FPDF):
    pass


def generate_ticket_pdf(booking: dict, ticket_path_label: str = "") -> bytes:
    """Build a landscape A4 ticket PDF from a booking dict (camelCase keys)."""
    flight = booking.get("flight") or {}
    booking_ref = booking.get("bookingRef", "")
    status = booking.get("status", "CONFIRMED")
    passengers = booking.get("passengers") or []
    if not passengers:
        passengers = [
            {"name": booking.get("passengerName", "Passenger"), "type": "Adult", "seatPreference": "Any"}
        ]

    pdf = TicketPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=False)
    pdf.add_page()
    page_w, page_h = pdf.w, pdf.h
    margin = 14
    card_w = page_w - margin * 2

    # Card background
    pdf.set_draw_color(*SLATE_200)
    pdf.set_fill_color(255, 255, 255)
    pdf.rect(margin, 14, card_w, page_h - 28, style="DF")

    # Header band
    pdf.set_fill_color(*TEAL)
    pdf.rect(margin, 14, card_w, 22, style="F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_xy(margin + 8, 18)
    pdf.cell(0, 8, "AeroMind e-Ticket")
    pdf.set_font("Helvetica", "", 11)
    pdf.set_xy(margin + 8, 26)
    pdf.cell(0, 6, _safe(f"Booking reference: {booking_ref}"))

    pdf.set_font("Helvetica", "B", 11)
    pdf.set_xy(page_w - margin - 90, 23)
    pdf.cell(82, 8, _safe(f"STATUS: {status}"), align="R")

    # Airline row
    airline_name = flight.get("airlineName", "Airline")
    airline_code = flight.get("airlineCode", "")
    color_hex = (flight.get("airlineColor") or "#0F6B5D").lstrip("#")
    try:
        airline_rgb = tuple(int(color_hex[i : i + 2], 16) for i in (0, 2, 4))
    except Exception:
        airline_rgb = TEAL

    y = 44
    pdf.set_fill_color(*airline_rgb)
    pdf.rect(margin + 8, y, 18, 18, style="F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_xy(margin + 8, y + 5)
    pdf.cell(18, 8, _safe(airline_code[:2] or "AM"), align="C")

    pdf.set_text_color(*SLATE_900)
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_xy(margin + 30, y)
    pdf.cell(0, 7, _safe(airline_name))
    pdf.set_text_color(*SLATE_500)
    pdf.set_font("Helvetica", "", 11)
    pdf.set_xy(margin + 30, y + 8)
    pdf.cell(0, 6, _safe(f"Flight {flight.get('flightNumber', '')}  |  Cabin: {flight.get('cabin', '')}  |  {flight.get('stopLabel', '')}"))

    # Route section
    y = 70
    pdf.set_fill_color(*TEAL_LIGHT)
    pdf.rect(margin + 8, y, card_w - 16, 34, style="F")

    pdf.set_text_color(*TEAL)
    pdf.set_font("Helvetica", "B", 30)
    pdf.set_xy(margin + 14, y + 4)
    pdf.cell(50, 14, _safe(flight.get("departureIata", "")))
    pdf.set_xy(page_w - margin - 64, y + 4)
    pdf.cell(50, 14, _safe(flight.get("arrivalIata", "")), align="R")

    pdf.set_text_color(*SLATE_900)
    pdf.set_font("Helvetica", "B", 12)
    origin_city = flight.get("departureCity") or flight.get("departureIata", "")
    dest_city = flight.get("arrivalCity") or flight.get("arrivalIata", "")
    pdf.set_xy(margin + 14, y + 20)
    pdf.cell(100, 8, _safe(origin_city))
    pdf.set_xy(page_w - margin - 114, y + 20)
    pdf.cell(100, 8, _safe(dest_city), align="R")

    pdf.set_text_color(*SLATE_500)
    pdf.set_font("Helvetica", "", 11)
    pdf.set_xy(margin + 14, y + 4)
    pdf.cell(card_w - 28, 34, _safe(f"{flight.get('duration', '')}"), align="C")

    # Flight details grid
    y = 112
    col_w = (card_w - 16) / 3
    details = [
        ("Departure date", flight.get("date", "")),
        ("Departure time", flight.get("departureTime", "")),
        ("Arrival time (local)", flight.get("arrivalTime", "")),
    ]
    for idx, (label, value) in enumerate(details):
        x = margin + 8 + idx * col_w
        pdf.set_fill_color(*BG)
        pdf.rect(x, y, col_w - 3, 18, style="F")
        pdf.set_text_color(*SLATE_500)
        pdf.set_font("Helvetica", "", 8)
        pdf.set_xy(x + 3, y + 2)
        pdf.cell(col_w - 9, 5, _safe(label.upper()))
        pdf.set_text_color(*SLATE_900)
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_xy(x + 3, y + 8)
        pdf.cell(col_w - 9, 7, _safe(value))

    # Passengers table
    y += 24
    pdf.set_text_color(*SLATE_900)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_xy(margin + 8, y)
    pdf.cell(0, 7, f"Passengers ({len(passengers)})")
    y += 8

    pdf.set_fill_color(*TEAL)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 9)
    headers = [("Passenger name", 95), ("Type", 30), ("Seat preference", 45), ("Seat number", 45)]
    x = margin + 8
    for label, width in headers:
        pdf.set_xy(x, y)
        pdf.cell(width, 7, label, fill=True)
        x += width
    y += 7

    pdf.set_font("Helvetica", "", 9)
    for idx, p in enumerate(passengers):
        if y > page_h - 62:
            break
        if idx % 2 == 1:
            pdf.set_fill_color(*BG)
        else:
            pdf.set_fill_color(255, 255, 255)
        pdf.set_text_color(*SLATE_900)
        x = margin + 8
        seat_number = p.get("seatNumber") or p.get("seat") or "Assigned at check-in"
        values = [
            p.get("name", ""),
            p.get("type", "Adult"),
            p.get("seatPreference", "Any"),
            seat_number,
        ]
        for (_, width), value in zip(headers, values):
            pdf.set_xy(x, y)
            pdf.cell(width, 7, _safe(value)[:40], fill=True)
            x += width
        y += 7

    # Footer / price
    footer_y = page_h - 36
    pdf.set_draw_color(*SLATE_200)
    pdf.line(margin + 8, footer_y - 4, margin + card_w - 8, footer_y - 8 + 4)

    currency = flight.get("currency") or booking.get("currency") or "USD"
    total_price = booking.get("totalPrice")
    pdf.set_text_color(*SLATE_500)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_xy(margin + 8, footer_y)
    pdf.cell(0, 6, _safe(f"Email: {booking.get('passengerEmail', '')}   |   Issued: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}"))

    pdf.set_text_color(*TEAL)
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_xy(page_w - margin - 100, footer_y - 1)
    pdf.cell(92, 7, _safe(f"Total: {currency} {total_price}"), align="R")

    pdf.set_text_color(*SLATE_500)
    pdf.set_font("Helvetica", "", 8)
    pdf.set_xy(margin + 8, footer_y + 7)
    pdf.cell(0, 5, _safe(ticket_path_label or "Please arrive at the airport at least 2 hours before departure. Keep this ticket for your records."))

    output = pdf.output()
    return bytes(output) if isinstance(output, (bytes, bytearray)) else output.encode("latin-1")
