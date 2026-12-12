# patch_tp.py - One-off patcher (already applied, do not rerun blindly): edits travelport/client.py (adds INDIAN_AIRPORTS + Indian-domestic fallback).

import pathlib, re

root = pathlib.Path(".")
client_p = root / "backend/app/flight_services/travelport/client.py"
text = client_p.read_text(encoding="utf-8-sig")

# 1) Indian airports constant after BASE_URL
if "INDIAN_AIRPORTS" not in text:
    text = text.replace(
        'BASE_URL = os.getenv("TRAVELPORT_BASE_URL", "https://api.pp.travelport.net/11")\n',
        'BASE_URL = os.getenv("TRAVELPORT_BASE_URL", "https://api.pp.travelport.net/11")\n\n'
        'INDIAN_AIRPORTS = {\n'
        '    "DEL", "BOM", "BLR", "MAA", "CCU", "HYD", "COK", "GOI", "PNQ", "AMD",\n'
        '    "JAI", "LKO", "IND", "PAT", "NAG", "BBI", "GAU", "SXR", "IXC", "UDR",\n'
        '    "VTZ", "RPR", "IXB", "IXA", "TRZ", "IXM", "KNU", "AJL", "IMF", "DMU",\n'
        '    "CJB", "IXE", "HYD", "BHO", "GAY", "JDH", "KQH", "IXJ", "SHL", "DIB",\n'
        '}\n',
        1,
    )

# 2) Replace TravelportClient.search_flights method
new_search_method = '''    def search_flights(self, from_iata, to_iata, depart_date, passengers=1, return_date=None, cabin="Economy"):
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

'''
text, n = re.subn(r'    def search_flights\(self,.*?        except Exception as e:\n            print\("Travelport search error:", e\)\n            return \[\]\n', new_search_method, text, count=1, flags=re.S)
assert n == 1, "search_flights replace failed"

# 3) Replace outer search_flights_api (broken syntax) with provider chain + fallback helpers
new_outer = '''def _normalize_iata(value):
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
    """Provider chain: Travelport live -> AviationStack -> fallback offers."""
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
                return results
        except Exception as exc:
            print("Travelport search error:", exc)

    results = _search_via_aviationstack(from_code, to_code, depart_date, passenger_count, cabin_name)
    if results:
        return results

    return _fallback_flights(from_code, to_code, depart_date, cabin_name)


'''
text, n = re.subn(r'def search_flights_api\(from_iata, to_iata.*?\n\ndef fetch_flight_status', new_outer + 'def fetch_flight_status', text, count=1, flags=re.S)
assert n == 1, "outer search replace failed"

client_p.write_text(text, encoding="utf-8")
print("client.py patched")

# 4) auth.py dotenv path fix: travelport -> app -> api/.env (remove one ..)
auth_p = root / "backend/app/flight_services/travelport/auth.py"
auth_text = auth_p.read_text(encoding="utf-8-sig")
auth_text = auth_text.replace(
    "os.path.join(os.path.dirname(__file__), '..', '..', '..', 'api', '.env')",
    "os.path.join(os.path.dirname(__file__), '..', '..', 'api', '.env')",
)
auth_p.write_text(auth_text, encoding="utf-8")
print("auth.py patched")
