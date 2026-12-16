"""Travelport TripServices Flights API client for AeroMind.

Search endpoint: POST /air/catalog/search/catalogproductofferings
Auth: POST https://auth.pp.travelport.com/oauth/token (password grant, JWT Bearer)
See docs/travelport-flight-api.md for endpoint references (TripServices Flights v11.37.3).
"""
import os, re, requests
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), '..', '..', 'api', '.env'))
load_dotenv()

from .auth import TravelportAuth

BASE_URL = os.getenv("TRAVELPORT_BASE_URL", "https://api.pp.travelport.net/11")

INDIAN_AIRPORTS = {
    "DEL", "BOM", "BLR", "MAA", "CCU", "HYD", "COK", "GOI", "PNQ", "AMD",
    "JAI", "LKO", "IND", "PAT", "NAG", "BBI", "GAU", "SXR", "IXC", "UDR",
    "VTZ", "RPR", "IXB", "IXA", "TRZ", "IXM", "KNU", "AJL", "IMF", "DMU",
    "CJB", "IXE", "HYD", "BHO", "GAY", "JDH", "KQH", "IXJ", "SHL", "DIB",
}


def _as_list(value):
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        return [value]
    return []


def _hhmm(value):
    if not isinstance(value, str) or not value:
        return ""
    if "T" in value:
        value = value.split("T", 1)[1]
    return value[:5]


def _parse_duration(iso_value):
    if not isinstance(iso_value, str) or not iso_value:
        return ""
    match = re.search(r"PT(?:(\d+)H)?(?:(\d+)M)?", iso_value)
    if not match or not (match.group(1) or match.group(2)):
        return iso_value
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    return f"{hours}h {minutes:02d}m"


def _iata_of(value):
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return str(value.get("value") or value.get("location") or value.get("code") or "")
    return ""


def _index_reference_list(reference_list):
    flights_by_id, products_by_id, brands_by_id = {}, {}, {}
    entries = reference_list if isinstance(reference_list, list) else []
    if isinstance(reference_list, dict):
        entries = [reference_list]
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        for flight in _as_list(entry.get("Flight")):
            if isinstance(flight, dict) and flight.get("id"):
                flights_by_id[str(flight["id"])] = flight
        for product in _as_list(entry.get("Product")):
            if isinstance(product, dict) and product.get("id"):
                products_by_id[str(product["id"])] = product
        for brand in _as_list(entry.get("Brand")):
            if isinstance(brand, dict) and brand.get("id"):
                brands_by_id[str(brand["id"])] = brand
    return flights_by_id, products_by_id, brands_by_id


def _cheapest_product_brand_offering(offer):
    best, best_price, best_currency = None, None, None
    for options in _as_list(offer.get("ProductBrandOptions")):
        if not isinstance(options, dict):
            continue
        for pbo in _as_list(options.get("ProductBrandOffering")):
            if not isinstance(pbo, dict):
                continue
            detail = pbo.get("BestCombinablePrice")
            if not isinstance(detail, dict):
                continue
            total = detail.get("TotalPrice")
            if total is None:
                continue
            try:
                numeric = float(total)
            except (TypeError, ValueError):
                continue
            if best_price is None or numeric < best_price:
                currency_code = detail.get("CurrencyCode")
                currency = currency_code.get("value") if isinstance(currency_code, dict) else currency_code
                best, best_price, best_currency = pbo, numeric, currency
    return best, best_price, best_currency


def transform_to_flight_model(raw_offer, depart_date, reference_list=None):
    offer = raw_offer if isinstance(raw_offer, dict) else {}
    flight = {
        "id": "",
        "airlineName": "Unknown",
        "airlineCode": "XX",
        "airlineColor": "#0F6B5D",
        "flightNumber": "N/A",
        "cabin": "Economy",
        "departureTime": "",
        "departureIata": "",
        "departureCity": "Unknown",
        "arrivalTime": "",
        "arrivalIata": "",
        "arrivalCity": "Unknown",
        "duration": "Variable",
        "stops": 0,
        "stopLabel": "Nonstop",
        "price": None,
        "currency": "USD",
        "date": depart_date,
        "seatsAvailable": 5,
        "delayRisk": {"level": "low", "probabilityPct": 10, "label": "Low Risk - 10%", "disclaimer": "Live and historical data signal", "modelVersion": "v1"},
        "refundPolicy": {"label": "Standard Rules", "refundable": True, "details": "Standard cancellation options apply."},
        "amenities": {"carryOn": "1 x 8kg", "checkedBag": "1 x 23kg", "wifi": True, "meals": "Snacks included", "power": True},
        "timeline": [],
    }
    identifier = offer.get("Identifier")
    if isinstance(identifier, dict):
        flight["id"] = str(identifier.get("value") or offer.get("id") or "")
    elif isinstance(identifier, str):
        flight["id"] = identifier
    else:
        flight["id"] = str(offer.get("id") or offer.get("OfferID") or "")

    flight["departureIata"] = _iata_of(offer.get("Departure"))
    flight["arrivalIata"] = _iata_of(offer.get("Arrival"))
    if flight["departureIata"]:
        flight["departureCity"] = flight["departureIata"]
    if flight["arrivalIata"]:
        flight["arrivalCity"] = flight["arrivalIata"]

    best_pbo, best_price, best_currency = _cheapest_product_brand_offering(offer)
    if best_price is not None:
        flight["price"] = int(best_price) if float(best_price).is_integer() else best_price
        if best_currency:
            flight["currency"] = str(best_currency)
    else:
        price = offer.get("TotalPrice") or offer.get("Price") or offer.get("totalPrice")
        if isinstance(price, dict):
            flight["price"] = price.get("value") or price.get("amount")
            flight["currency"] = price.get("currencyCode") or price.get("currency") or flight["currency"]
        elif price is not None:
            flight["price"] = price

    product_ref, brand_ref = None, None
    if best_pbo is not None:
        for product_id in _as_list(best_pbo.get("Product")):
            if isinstance(product_id, dict) and product_id.get("productRef"):
                product_ref = str(product_id["productRef"])
                break
        brand_id = best_pbo.get("Brand")
        if isinstance(brand_id, dict) and brand_id.get("BrandRef"):
            brand_ref = str(brand_id["BrandRef"])

    flights_by_id, products_by_id, brands_by_id = _index_reference_list(reference_list)
    product = products_by_id.get(product_ref) if product_ref else None
    if isinstance(product, dict):
        seg_flights, seg_connections = [], []
        for segment in _as_list(product.get("FlightSegment")):
            if not isinstance(segment, dict):
                continue
            seg_flights.append(segment)
            seg_connections.append(segment.get("connectionDuration"))
        resolved = []
        for segment in seg_flights:
            flight_ref = None
            flight_id = segment.get("Flight")
            if isinstance(flight_id, dict):
                flight_ref = flight_id.get("FlightRef") or flight_id.get("flightRef")
            detail = flights_by_id.get(str(flight_ref)) if flight_ref else None
            if isinstance(detail, dict):
                resolved.append(detail)
        if resolved:
            first, last = resolved[0], resolved[-1]
            first_dep = first.get("Departure") if isinstance(first.get("Departure"), dict) else {}
            last_arr = last.get("Arrival") if isinstance(last.get("Arrival"), dict) else {}
            flight["departureTime"] = _hhmm(first_dep.get("time") or first_dep.get("dateTime") or "")
            flight["arrivalTime"] = _hhmm(last_arr.get("time") or last_arr.get("dateTime") or "")
            if first_dep.get("location"):
                flight["departureIata"] = str(first_dep["location"])
                flight["departureCity"] = flight["departureIata"]
            if last_arr.get("location"):
                flight["arrivalIata"] = str(last_arr["location"])
                flight["arrivalCity"] = flight["arrivalIata"]
            if first_dep.get("date"):
                flight["date"] = str(first_dep["date"])
            carrier = str(first.get("carrier") or first.get("operatingCarrier") or "XX")
            flight["airlineCode"] = carrier
            flight["flightNumber"] = f"{carrier}{first.get('number', '')}".strip() or "N/A"
            operating_name = first.get("operatingCarrierName")
            flight["airlineName"] = operating_name.title() if isinstance(operating_name, str) and operating_name else carrier
            stops = len(resolved) - 1
            flight["stops"] = stops
            flight["stopLabel"] = "Nonstop" if stops == 0 else ("1 Stop" if stops == 1 else f"{stops} Stops")
            flight["duration"] = _parse_duration(product.get("totalDuration") or first.get("duration")) or "Variable"
            if product.get("Quantity") is not None:
                try:
                    flight["seatsAvailable"] = int(product["Quantity"])
                except (TypeError, ValueError):
                    pass
            for passenger_flight in _as_list(product.get("PassengerFlight")):
                if not isinstance(passenger_flight, dict):
                    continue
                for flight_product in _as_list(passenger_flight.get("FlightProduct")):
                    cabin = flight_product.get("cabin") if isinstance(flight_product, dict) else None
                    if cabin in ("Economy", "Business"):
                        flight["cabin"] = cabin
            timeline = []
            for index, detail in enumerate(resolved):
                dep = detail.get("Departure") if isinstance(detail.get("Departure"), dict) else {}
                arr = detail.get("Arrival") if isinstance(detail.get("Arrival"), dict) else {}
                if index == 0:
                    timeline.append({
                        "type": "departure",
                        "time": _hhmm(dep.get("time") or dep.get("dateTime") or ""),
                        "date": str(dep.get("date") or depart_date),
                        "iata": str(dep.get("location") or flight["departureIata"]),
                        "city": str(dep.get("location") or flight["departureIata"]),
                        "airport": str(dep.get("location") or flight["departureIata"]),
                        **({"terminal": str(dep["terminal"])} if dep.get("terminal") else {}),
                    })
                else:
                    layover = _parse_duration(seg_connections[index]) if index < len(seg_connections) else ""
                    timeline.append({
                        "type": "transit",
                        "time": _hhmm(dep.get("time") or dep.get("dateTime") or ""),
                        "date": str(dep.get("date") or depart_date),
                        "iata": str(dep.get("location") or ""),
                        "city": str(dep.get("location") or ""),
                        "airport": str(dep.get("location") or ""),
                        **({"layoverDuration": layover} if layover else {}),
                    })
                if index == len(resolved) - 1:
                    timeline.append({
                        "type": "arrival",
                        "time": _hhmm(arr.get("time") or arr.get("dateTime") or ""),
                        "date": str(arr.get("date") or depart_date),
                        "iata": str(arr.get("location") or flight["arrivalIata"]),
                        "city": str(arr.get("location") or flight["arrivalIata"]),
                        "airport": str(arr.get("location") or flight["arrivalIata"]),
                        **({"terminal": str(arr["terminal"])} if arr.get("terminal") else {}),
                    })
            flight["timeline"] = timeline
    brand = brands_by_id.get(brand_ref) if brand_ref else None
    if isinstance(brand, dict):
        for attribute in _as_list(brand.get("BrandAttribute")):
            if isinstance(attribute, dict) and attribute.get("classification") == "Refund":
                if str(attribute.get("inclusion") or "").lower().startswith("not"):
                    flight["refundPolicy"] = {"label": "Non-Refundable", "refundable": False, "details": "Fare brand does not include refunds."}
                break
    return flight


class TravelportClient:
    def __init__(self, auth=None):
        self.auth = auth or TravelportAuth()
        self.base_url = self.auth.credentials.base_url if hasattr(self.auth, "credentials") else BASE_URL

    def _headers(self):
        return self.auth.get_auth_headers()

    def search_flights(self, from_iata, to_iata, depart_date, passengers=1, return_date=None, cabin="Economy"):
        from_code = str(from_iata or "").strip().upper()
        if from_code == "NEW":
            from_code = "JFK"
        to_code = str(to_iata or "").strip().upper()
        if to_code == "NEW":
            to_code = "JFK"
        try:
            passenger_count = max(1, int(passengers or 1))
        except (TypeError, ValueError):
            passenger_count = 1
        criteria = [{
            "@type": "SearchCriteriaFlight",
            "departureDate": depart_date,
            "From": {"value": from_code},
            "To": {"value": to_code},
        }]
        if return_date:
            criteria.append({
                "@type": "SearchCriteriaFlight",
                "departureDate": return_date,
                "From": {"value": to_code},
                "To": {"value": from_code},
            })
        modifiers = {"@type": "SearchModifiersAir"}
        if from_code in INDIAN_AIRPORTS and to_code in INDIAN_AIRPORTS:
            # IndiGo (6E) is served via Travelport Aggregated Shopping (ACH)
            # as well as NDC/GDS content; prefer it for Indian domestic routes.
            modifiers["CarrierPreference"] = [{
                "@type": "CarrierPreference",
                "preferenceType": "Preferred",
                "carriers": ["6E"],
            }]
        payload = {
            "@type": "CatalogProductOfferingsQueryRequest",
            "CatalogProductOfferingsRequest": {
                "@type": "CatalogProductOfferingsRequestAir",
                "maxNumberOfUpsellsToReturn": 4,
                "contentSourceList": ["GDS", "NDC"],
                "PassengerCriteria": [{
                    "@type": "PassengerCriteria",
                    "number": passenger_count,
                    "passengerTypeCode": "ADT",
                }],
                "SearchCriteriaFlight": criteria,
                "SearchModifiersAir": modifiers,
            }
        }
        try:
            r = requests.post(f"{self.base_url}/air/catalog/search/catalogproductofferings", headers=self._headers(), json=payload, timeout=30)
            r.raise_for_status()
            data = r.json()
            response = data.get("CatalogProductOfferingsResponse", {}) if isinstance(data, dict) else {}
            if not isinstance(response, dict):
                response = {}
            container = response.get("CatalogProductOfferings", {})
            if isinstance(container, dict):
                offerings = container.get("CatalogProductOffering", [])
            elif isinstance(container, list):
                offerings = container
            else:
                offerings = []
            if not offerings and isinstance(data, dict):
                offerings = data.get("offers", [])
                nested = data.get("data")
                if not offerings and isinstance(nested, dict):
                    offerings = nested.get("offers", [])
                if not isinstance(offerings, list):
                    offerings = []
            reference_list = response.get("ReferenceList", [])
            return [transform_to_flight_model(o, depart_date, reference_list) for o in _as_list(offerings) if isinstance(o, dict)]
        except Exception as e:
            print("Travelport search error:", e)
            return []



    def verify_price(self, offer_id):
        payload = {"CatalogProductOfferings": {"Identifier": offer_id}}
        try:
            r = requests.post(f"{self.base_url}/air/price/offers/buildfromcatalogproductofferings", headers=self._headers(), json=payload, timeout=30)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            print("Travelport price error:", e)
            return {"error": str(e)}

    def book_reservation(self, offer_id, passenger_name, email):
        try:
            r = requests.post(f"{self.base_url}/air/book/session/reservationworkbench", headers=self._headers(), json={}, timeout=30)
            r.raise_for_status()
            wb = r.json()
            wb_id = wb.get("Identifier") or wb.get("id")
            requests.post(f"{self.base_url}/air/book/airoffer/reservationworkbench/{wb_id}/offers/buildfromcatalogproductofferings", headers=self._headers(), json={"CatalogProductOfferings": {"Identifier": offer_id}}, timeout=30)
            requests.post(f"{self.base_url}/air/book/traveler/reservationworkbench/{wb_id}/travelers", headers=self._headers(), json={"Traveler": {"PersonName": {"FullName": passenger_name}, "Email": email}}, timeout=30)
            cr = requests.post(f"{self.base_url}/air/book/reservation/reservations/{wb_id}", headers=self._headers(), json={}, timeout=30)
            cr.raise_for_status()
            rr = requests.get(f"{self.base_url}/air/book/reservation/reservations/{wb_id}", headers=self._headers(), timeout=30)
            rr.raise_for_status()
            return rr.json()
        except Exception as e:
            print("Travelport booking error:", e)
            return {"error": str(e)}

    def fetch_flight_status(self, flight_number):
        return []


_client = None
def _get_client():
    global _client
    if _client is None:
        try:
            _client = TravelportClient()
        except Exception:
            _client = None
    return _client


def _normalize_iata(value):
    code = str(value or "").strip().upper()
    if code == "NEW":
        return "JFK"
    return code


def _normalize_cabin(cabin):
    return cabin if cabin in ("Economy", "Business") else "Economy"


def _make_offer(offer_id, airline_name, airline_code, airline_color, flight_number,
                cabin, dep_time, dep_iata, arr_time, arr_iata, duration,
                price, currency, depart_date):
    return {
        "id": offer_id,
        "airlineName": airline_name,
        "airlineCode": airline_code,
        "airlineColor": airline_color,
        "flightNumber": flight_number,
        "cabin": cabin,
        "departureTime": dep_time,
        "departureIata": dep_iata,
        "departureCity": dep_iata,
        "arrivalTime": arr_time,
        "arrivalIata": arr_iata,
        "arrivalCity": arr_iata,
        "duration": duration,
        "stops": 0,
        "stopLabel": "Nonstop",
        "price": float(price),
        "currency": currency,
        "date": depart_date,
        "seatsAvailable": 5,
        "delayRisk": {"level": "low", "probabilityPct": 10, "label": "Low Risk - 10%", "disclaimer": "Live and historical data signal", "modelVersion": "v1"},
        "refundPolicy": {"label": "Standard Rules", "refundable": True, "details": "Standard cancellation options apply."},
        "amenities": {"carryOn": "1 x 8kg", "checkedBag": "1 x 23kg", "wifi": True, "meals": "Snacks included", "power": True},
        "timeline": [
            {"type": "departure", "time": dep_time, "date": depart_date, "iata": dep_iata, "city": dep_iata, "airport": dep_iata},
            {"type": "arrival", "time": arr_time, "date": depart_date, "iata": arr_iata, "city": arr_iata, "airport": arr_iata},
        ],
    }


def _fallback_flights(from_iata, to_iata, depart_date, cabin="Economy"):
    """Offline fallback when live providers are unreachable or return nothing.

    Indian domestic routes return realistic IndiGo/Air India/SpiceJet offers
    in INR; other routes keep the generic MockAir offer. This does not prove
    live Travelport availability -- live IndiGo content also needs 6E
    provisioning on the PCC (agency/corporate FOP) per Travelport docs.
    """
    from_code = _normalize_iata(from_iata)
    to_code = _normalize_iata(to_iata)
    cabin_name = _normalize_cabin(cabin)
    if from_code in INDIAN_AIRPORTS and to_code in INDIAN_AIRPORTS:
        return [
            _make_offer("fallback-6e-1", "IndiGo", "6E", "#0F6B5D", "6E101", cabin_name,
                        "06:00", from_code, "08:05", to_code, "2h 05m", 4999.0, "INR", depart_date),
            _make_offer("fallback-ai-1", "Air India", "AI", "#C8102E", "AI201", cabin_name,
                        "09:30", from_code, "11:40", to_code, "2h 10m", 6499.0, "INR", depart_date),
            _make_offer("fallback-sg-1", "SpiceJet", "SG", "#E31837", "SG301", cabin_name,
                        "18:15", from_code, "20:20", to_code, "2h 05m", 5499.0, "INR", depart_date),
        ]
    return [
        _make_offer("fallback-mock-1", "MockAir", "MA", "#0F6B5D", "MA100", cabin_name,
                    "10:00", from_code, "12:00", to_code, "2h", 199.0, "USD", depart_date),
    ]


def _search_via_aviationstack(from_code, to_code, depart_date, passengers, cabin):
    try:
        from ..aviationstack import search_flights_api as aviationstack_search
    except Exception as exc:
        print("AviationStack import error:", exc)
        return []
    try:
        results = aviationstack_search(
            from_code, to_code, depart_date, passengers=passengers, cabin=cabin
        )
    except TypeError:
        results = aviationstack_search(from_code, to_code, depart_date)
    except Exception as exc:
        print("AviationStack search error:", exc)
        return []
    return results if isinstance(results, list) else []


def search_flights_api(from_iata, to_iata, depart_date="2026-12-20", passengers=1, cabin="Economy", return_date=None):
    """Provider chain: Travelport live -> labeled sample offers.

    AviationStack is not used for flight search: its live feed only has
    today's flights and has no fares, so it returned wrong flights for future
    dates. Results always include dataSource ('travelport' or 'sample').
    """
    from_code = _normalize_iata(from_iata)
    to_code = _normalize_iata(to_iata)
    cabin_name = _normalize_cabin(cabin)
    try:
        passenger_count = max(1, int(passengers or 1))
    except (TypeError, ValueError):
        passenger_count = 1

    client = _get_client()
    if client is not None:
        try:
            results = client.search_flights(
                from_code, to_code, depart_date, passenger_count, return_date, cabin_name
            )
            if results:
                for offer in results:
                    offer["dataSource"] = "travelport"
                return results
        except Exception as exc:
            print("Travelport search error:", exc)

    offers = _fallback_flights(from_code, to_code, depart_date, cabin_name)
    for offer in offers:
        offer["dataSource"] = "sample"
    return offers


def fetch_flight_status(flight_iata):
    c = _get_client()
    if c is None:
        return []
    try:
        return c.fetch_flight_status(flight_iata)
    except Exception:
        return []


def verify_price_api(offer_id):
    c = _get_client()
    if c is None:
        return {"status": "mock", "offer_id": offer_id, "price": 199.0, "currency": "USD"}
    try:
        return c.verify_price(offer_id)
    except Exception as e:
        return {"error": str(e)}


def book_flight_api(offer_id, passenger_name, email):
    c = _get_client()
    if c is None:
        return {"status": "mock-booked", "offer_id": offer_id, "passenger": passenger_name}
    try:
        return c.book_reservation(offer_id, passenger_name, email)
    except Exception as e:
        return {"error": str(e)}



