# ==========================================================
# LOCATION & DATE NORMALIZER
# ==========================================================
#
# Converts naturally typed locations ("bangalore", "new york",
# "london heathrow") into IATA airport codes ("BLR", "JFK", "LHR")
# and naturally typed dates ("tomorrow", "25 dec 2026", "next friday")
# into ISO format ("2026-12-11").
#
# If a location cannot be matched to any known airport/city,
# the lookup returns None -> the caller reports "Location not found".

import re
from datetime import datetime, timedelta
from difflib import get_close_matches

# ----------------------------------------------------------
# 1. Airport / city database (major airports)
#    key: lowercase search name -> (IATA code, display name)
# ----------------------------------------------------------

_AIRPORTS = {
    # India
    "bangalore": ("BLR", "Kempegowda Intl, Bangalore"),
    "bengaluru": ("BLR", "Kempegowda Intl, Bangalore"),
    "blr": ("BLR", "Kempegowda Intl, Bangalore"),
    "mumbai": ("BOM", "Chhatrapati Shivaji Maharaj Intl, Mumbai"),
    "bombay": ("BOM", "Chhatrapati Shivaji Maharaj Intl, Mumbai"),
    "bom": ("BOM", "Chhatrapati Shivaji Maharaj Intl, Mumbai"),
    "delhi": ("DEL", "Indira Gandhi Intl, New Delhi"),
    "new delhi": ("DEL", "Indira Gandhi Intl, New Delhi"),
    "del": ("DEL", "Indira Gandhi Intl, New Delhi"),
    "chennai": ("MAA", "Chennai Intl, Chennai"),
    "madras": ("MAA", "Chennai Intl, Chennai"),
    "hyderabad": ("HYD", "Rajiv Gandhi Intl, Hyderabad"),
    "kolkata": ("CCU", "Netaji Subhas Chandra Bose Intl, Kolkata"),
    "calcutta": ("CCU", "Netaji Subhas Chandra Bose Intl, Kolkata"),
    "cochin": ("COK", "Cochin Intl, Kochi"),
    "kochi": ("COK", "Cochin Intl, Kochi"),
    "goa": ("GOI", "Dabolim Airport, Goa"),
    "pune": ("PNQ", "Pune Airport, Pune"),
    "ahmedabad": ("AMD", "Sardar Vallabhbhai Patel Intl, Ahmedabad"),
    "jaipur": ("JAI", "Jaipur Intl, Jaipur"),
    "trivandrum": ("TRV", "Trivandrum Intl, Thiruvananthapuram"),
    "lucknow": ("LKO", "Chaudhary Charan Singh Intl, Lucknow"),
    "guwahati": ("GAU", "Lokpriya Gopinath Bordoloi Intl, Guwahati"),
    "srinagar": ("SXR", "Srinagar Airport, Srinagar"),
    "manali": ("KUU", "Bhuntar Airport, Kullu/Manali"),
    "amritsar": ("ATQ", "Sri Guru Ram Dass Jee Intl, Amritsar"),

    # USA
    "new york": ("JFK", "John F. Kennedy Intl, New York"),
    "nyc": ("JFK", "John F. Kennedy Intl, New York"),
    "jfk": ("JFK", "John F. Kennedy Intl, New York"),
    "newark": ("EWR", "Newark Liberty Intl, Newark"),
    "los angeles": ("LAX", "Los Angeles Intl, Los Angeles"),
    "lax": ("LAX", "Los Angeles Intl, Los Angeles"),
    "san francisco": ("SFO", "San Francisco Intl, San Francisco"),
    "sfo": ("SFO", "San Francisco Intl, San Francisco"),
    "chicago": ("ORD", "O'Hare Intl, Chicago"),
    "chicago midway": ("MDW", "Chicago Midway Intl, Chicago"),
    "boston": ("BOS", "Logan Intl, Boston"),
    "seattle": ("SEA", "Seattle-Tacoma Intl, Seattle"),
    "miami": ("MIA", "Miami Intl, Miami"),
    "washington": ("IAD", "Washington Dulles Intl, Washington"),
    "dallas": ("DFW", "Dallas/Fort Worth Intl, Dallas"),
    "houston": ("IAH", "George Bush Intercontinental, Houston"),
    "atlanta": ("ATL", "Hartsfield-Jackson Intl, Atlanta"),
    "denver": ("DEN", "Denver Intl, Denver"),
    "las vegas": ("LAS", "Harry Reid Intl, Las Vegas"),
    "orlando": ("MCO", "Orlando Intl, Orlando"),
    "philadelphia": ("PHL", "Philadelphia Intl, Philadelphia"),
    "phoenix": ("PHX", "Sky Harbor Intl, Phoenix"),
    "austin": ("AUS", "Austin-Bergstrom Intl, Austin"),
    "san diego": ("SAN", "San Diego Intl, San Diego"),
    "detroit": ("DTW", "Detroit Metro Wayne County, Detroit"),
    "minneapolis": ("MSP", "Minneapolis-St Paul Intl, Minneapolis"),

    # Europe
    "london": ("LHR", "Heathrow Airport, London"),
    "london heathrow": ("LHR", "Heathrow Airport, London"),
    "heathrow": ("LHR", "Heathrow Airport, London"),
    "london gatwick": ("LGW", "Gatwick Airport, London"),
    "gatwick": ("LGW", "Gatwick Airport, London"),
    "london stansted": ("STN", "Stansted Airport, London"),
    "manchester": ("MAN", "Manchester Airport, Manchester"),
    "birmingham uk": ("BHX", "Birmingham Airport, Birmingham"),
    "edinburgh": ("EDI", "Edinburgh Airport, Edinburgh"),
    "dublin": ("DUB", "Dublin Airport, Dublin"),
    "paris": ("CDG", "Charles de Gaulle Airport, Paris"),
    "paris orly": ("ORY", "Orly Airport, Paris"),
    "frankfurt": ("FRA", "Frankfurt Airport, Frankfurt"),
    "munich": ("MUC", "Munich Airport, Munich"),
    "berlin": ("BER", "Berlin Brandenburg Airport, Berlin"),
    "amsterdam": ("AMS", "Amsterdam Airport Schiphol, Amsterdam"),
    "brussels": ("BRU", "Brussels Airport, Brussels"),
    "zurich": ("ZRH", "Zurich Airport, Zurich"),
    "geneva": ("GVA", "Geneva Airport, Geneva"),
    "vienna": ("VIE", "Vienna Intl Airport, Vienna"),
    "madrid": ("MAD", "Adolfo Suarez Barajas Airport, Madrid"),
    "barcelona": ("BCN", "Barcelona-El Prat Airport, Barcelona"),
    "rome": ("FCO", "Leonardo da Vinci-Fiumicino Airport, Rome"),
    "milan": ("MXP", "Milan Malpensa Airport, Milan"),
    "lisbon": ("LIS", "Lisbon Airport, Lisbon"),
    "copenhagen": ("CPH", "Copenhagen Airport, Copenhagen"),
    "stockholm": ("ARN", "Stockholm Arlanda Airport, Stockholm"),
    "oslo": ("OSL", "Oslo Airport, Oslo"),
    "helsinki": ("HEL", "Helsinki-Vantaa Airport, Helsinki"),
    "athens": ("ATH", "Athens Intl Airport, Athens"),
    "istanbul": ("IST", "Istanbul Airport, Istanbul"),
    "moscow": ("SVO", "Sheremetyevo Intl Airport, Moscow"),
    "prague": ("PRG", "Vaclav Havel Airport, Prague"),
    "warsaw": ("WAW", "Chopin Airport, Warsaw"),
    "budapest": ("BUD", "Budapest Ferenc Liszt Intl, Budapest"),

    # Middle East & Asia
    "dubai": ("DXB", "Dubai Intl Airport, Dubai"),
    "abu dhabi": ("AUH", "Zayed Intl Airport, Abu Dhabi"),
    "doha": ("DOH", "Hamad Intl Airport, Doha"),
    "dammam": ("DMM", "King Fahd Intl Airport, Dammam"),
    "riyadh": ("RUH", "King Khalid Intl Airport, Riyadh"),
    "jeddah": ("JED", "King Abdulaziz Intl Airport, Jeddah"),
    "muscat": ("MCT", "Muscat Intl Airport, Muscat"),
    "kuwait city": ("KWI", "Kuwait Intl Airport, Kuwait"),
    "bahrain": ("BAH", "Bahrain Intl Airport, Bahrain"),
    "singapore": ("SIN", "Changi Airport, Singapore"),
    "kuala lumpur": ("KUL", "KLIA, Kuala Lumpur"),
    "bangkok": ("BKK", "Suvarnabhumi Airport, Bangkok"),
    "phuket": ("HKT", "Phuket Intl Airport, Phuket"),
    "hong kong": ("HKG", "Hong Kong Intl Airport, Hong Kong"),
    "taipei": ("TPE", "Taoyuan Intl Airport, Taipei"),
    "seoul": ("ICN", "Incheon Intl Airport, Seoul"),
    "tokyo": ("NRT", "Narita Intl Airport, Tokyo"),
    "osaka": ("KIX", "Kansai Intl Airport, Osaka"),
    "beijing": ("PEK", "Beijing Capital Intl Airport, Beijing"),
    "shanghai": ("PVG", "Pudong Intl Airport, Shanghai"),
    "shenzhen": ("SZX", "Bao'an Intl Airport, Shenzhen"),
    "jakarta": ("CGK", "Soekarno-Hatta Intl Airport, Jakarta"),
    "manila": ("MNL", "Ninoy Aquino Intl Airport, Manila"),
    "hanoi": ("HAN", "Noi Bai Intl Airport, Hanoi"),
    "ho chi minh city": ("SGN", "Tan Son Nhat Intl Airport, Ho Chi Minh City"),
    "colombo": ("CMB", "Bandaranaike Intl Airport, Colombo"),
    "kathmandu": ("KTM", "Tribhuvan Intl Airport, Kathmandu"),
    "dhaka": ("DAC", "Hazrat Shahjalal Intl Airport, Dhaka"),
    "karachi": ("KHI", "Jinnah Intl Airport, Karachi"),
    "lahore": ("LHE", "Allama Iqbal Intl Airport, Lahore"),
    "islamabad": ("ISB", "Islamabad Intl Airport, Islamabad"),
    "tel aviv": ("TLV", "Ben Gurion Airport, Tel Aviv"),

    # Other
    "sydney": ("SYD", "Kingsford Smith Airport, Sydney"),
    "melbourne": ("MEL", "Tullamarine Airport, Melbourne"),
    "brisbane": ("BNE", "Brisbane Airport, Brisbane"),
    "perth": ("PER", "Perth Airport, Perth"),
    "auckland": ("AKL", "Auckland Airport, Auckland"),
    "toronto": ("YYZ", "Pearson Intl Airport, Toronto"),
    "vancouver": ("YVR", "Vancouver Intl Airport, Vancouver"),
    "montreal": ("YUL", "Trudeau Intl Airport, Montreal"),
    "mexico city": ("MEX", "Benito Juarez Intl Airport, Mexico City"),
    "cancun": ("CUN", "Cancun Intl Airport, Cancun"),
    "sao paulo": ("GRU", "Guarulhos Intl Airport, Sao Paulo"),
    "rio de janeiro": ("GIG", "Galeao Intl Airport, Rio de Janeiro"),
    "buenos aires": ("EZE", "Ezeiza Intl Airport, Buenos Aires"),
    "santiago": ("SCL", "Arturo Merino Benitez Airport, Santiago"),
    "bogota": ("BOG", "El Dorado Intl Airport, Bogota"),
    "lima": ("LIM", "Jorge Chavez Intl Airport, Lima"),
    "cape town": ("CPT", "Cape Town Intl Airport, Cape Town"),
    "johannesburg": ("JNB", "O.R. Tambo Intl Airport, Johannesburg"),
    "cairo": ("CAI", "Cairo Intl Airport, Cairo"),
    "nairobi": ("NBO", "Jomo Kenyatta Intl Airport, Nairobi"),
    "lagos": ("LOS", "Murtala Muhammed Airport, Lagos"),
    "casablanca": ("CMN", "Mohammed V Intl Airport, Casablanca"),
    "marrakech": ("RAK", "Menara Airport, Marrakech"),
    "bali": ("DPS", "Ngurah Rai Intl Airport, Bali/Denpasar"),
    "maldives": ("MLE", "Velana Intl Airport, Maldives"),
    "male": ("MLE", "Velana Intl Airport, Maldives"),
    "port louis": ("MRU", "Sir Seewoosagur Ramgoolam Intl, Mauritius"),
    "reunion": ("RUN", "Roland Garros Airport, Reunion"),
    "san francisco bay area": ("SFO", "San Francisco Intl, San Francisco"),
    "sf": ("SFO", "San Francisco Intl, San Francisco"),
}

# Reverse map: IATA code -> (IATA, display) so "BLR" passes through.
_IATA_LOOKUP = {code: (code, name) for code, name in _AIRPORTS.values()}

# All searchable names for fuzzy matching.
_ALL_NAMES = list(_AIRPORTS.keys())


def normalize_location(location: str) -> tuple:
    """
    Convert a free-text location to (IATA code, display name).

    Returns (None, None) when the location is not recognized.
    """
    if not location:
        return None, None

    cleaned = location.strip().lower()

    # Empty after cleaning.
    if not cleaned:
        return None, None

    # 1. Already an IATA code (e.g. "BLR").
    if cleaned in _IATA_LOOKUP:
        return _IATA_LOOKUP[cleaned]

    # 2. Remove common filler words users type.
    fillers = ["airport", "intl", "international", "city"]
    words = [w for w in cleaned.split() if w not in fillers]
    without_fillers = " ".join(words)
    if without_fillers and without_fillers in _AIRPORTS:
        return _AIRPORTS[without_fillers]

    # 3. Exact name match.
    if cleaned in _AIRPORTS:
        return _AIRPORTS[cleaned]

    # 4. Fuzzy match (handles typos like "banglore", "mumbay").
    close = get_close_matches(cleaned, _ALL_NAMES, n=1, cutoff=0.8)
    if close:
        return _AIRPORTS[close[0]]

    # 5. Substring match (e.g. "kempegowda bangalore flight").
    for name in _ALL_NAMES:
        if len(name) > 4 and name in cleaned:
            return _AIRPORTS[name]

    # Not found anywhere.
    return None, None


def is_valid_location(location: str) -> bool:
    """Check whether a location can be resolved to an airport."""
    return normalize_location(location)[0] is not None


# ----------------------------------------------------------
# 2. Date normalization
# ----------------------------------------------------------

_MONTH_NAMES = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6,
    "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9,
    "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}


def normalize_date(value: str, today: datetime = None) -> tuple:
    """
    Convert a naturally typed date to ISO format (YYYY-MM-DD).

    Supports: "tomorrow", "today", "next friday", "25 dec 2026",
    "dec 25, 2026", "2026-12-25", "25/12/2026", "december 25th".

    Returns (iso_date, error_message). On success error_message is None.
    """
    if not value:
        return None, "No date provided."

    text = str(value).strip().lower()
    today = today or datetime.now()
    today = today.replace(hour=0, minute=0, second=0, microsecond=0)

    # Already ISO format.
    try:
        return datetime.strptime(text, "%Y-%m-%d").date().isoformat(), None
    except ValueError:
        pass

    # Relative keywords.
    weekdays = ["monday", "tuesday", "wednesday", "thursday",
                "friday", "saturday", "sunday"]

    if text in ("today", "now"):
        return today.date().isoformat(), None
    if text == "tomorrow":
        return (today + timedelta(days=1)).date().isoformat(), None
    if text == "day after tomorrow":
        return (today + timedelta(days=2)).date().isoformat(), None
    if text == "yesterday":
        return None, "Departure date cannot be in the past."

    # "next <weekday>" or bare "<weekday>".
    base = text.replace("next ", "").replace("this ", "").strip()
    if base in weekdays:
        target = weekdays.index(base)
        days_ahead = (target - today.weekday() + 7) % 7 or 7
        return (today + timedelta(days=days_ahead)).date().isoformat(), None

    # Numeric formats: DD/MM/YYYY, DD-MM-YYYY (assume day first).
    for sep in ("/", "-", "."):
        parts = text.split(sep)
        if len(parts) == 3 and all(p.isdigit() for p in parts):
            a, b, c = int(parts[0]), int(parts[1]), int(parts[2])
            # "2026-12-25" style -> year first, otherwise day first.
            if a > 31:
                y, m, d = a, b, c
            else:
                d, m, y = a, b, c
            try:
                return datetime(y, m, d).date().isoformat(), None
            except ValueError:
                return None, f"'{value}' is not a valid date."

    # "25 dec 2026", "25 december 2026", "dec 25 2026", "25 dec".
    tokens = [t.strip(",.") for t in text.split()]
    tokens = [t for t in tokens if t]

    month = None
    day = None
    year = None

    for token in tokens:
        # Strip ordinal suffixes from day numbers: "25th" -> "25".
        if token.isdigit() is False and token[:-2].isdigit() and \
                token[-2:] in ("th", "st", "nd", "rd"):
            token = token[:-2]
        if token in _MONTH_NAMES:
            month = _MONTH_NAMES[token]
        elif token.isdigit():
            num = int(token)
            if num >= 1000:
                year = num
            elif 1 <= num <= 31 and day is None:
                day = num

    if month:
        try:
            parsed = datetime(year or today.year, month, day or 1)
            # Assume next occurrence when the year is not given.
            if not year and parsed.date() < today.date():
                parsed = datetime(today.year + 1, month, day or 1)
            return parsed.date().isoformat(), None
        except ValueError:
            return None, f"'{value}' is not a valid date."

    return None, f"Could not understand the date '{value}'." \
        " Try formats like '2026-12-25' or '25 dec 2026'."


def resolve_past_date(iso_date: str, user_text: str = "", today: datetime = None):
    """Handle ISO dates that are before today.

    If the user gave no year, move the date to the next upcoming year.
    If the user gave an explicit year, return an error instead.
    Returns (fixed_iso_date, error_message).
    """
    if not iso_date:
        return None, "No date provided."
    try:
        parsed = datetime.strptime(iso_date, "%Y-%m-%d")
    except ValueError:
        return None, f"'{iso_date}' is not a valid date."
    today_date = (today or datetime.now()).date()
    if parsed.date() >= today_date:
        return iso_date, None

    # Explicit year in the user message means the past date was intentional.
    if re.search(r"\b(?:19|20)\d{2}\b", user_text or ""):
        return None, (
            f"The date {iso_date} is in the past. "
            "Please choose a future date."
        )

    year = today_date.year
    while True:
        try:
            candidate = parsed.replace(year=year).date()
        except ValueError:
            # Handles 29 February in a non-leap year.
            year += 1
            continue
        if candidate >= today_date:
            return candidate.isoformat(), None
        year += 1
