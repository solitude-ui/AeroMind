# probe2_tp.py - Live Travelport probe variant (manual debug): like probe_tp.py, smaller payload check. Needs network+creds.

import sys, json
sys.path.insert(0, 'backend')
from dotenv import load_dotenv
load_dotenv('backend/app/api/.env')
from app.flight_services.travelport.client import TravelportClient
import requests
c = TravelportClient()
payload = {
    '@type': 'CatalogProductOfferingsQueryRequest',
    'CatalogProductOfferingsRequest': {
        '@type': 'CatalogProductOfferingsRequestAir',
        'maxNumberOfUpsellsToReturn': 4,
        'contentSourceList': ['NDC'],
        'PassengerCriteria': [{'@type': 'PassengerCriteria', 'number': 1, 'passengerTypeCode': 'ADT'}],
        'SearchCriteriaFlight': [{'@type': 'SearchCriteriaFlight', 'departureDate': '2027-01-21', 'From': {'value': 'JFK'}, 'To': {'value': 'LHR'}}],
        'SearchModifiersAir': {'@type': 'SearchModifiersAir'}
    }
}
r = requests.post(f"{c.base_url}/air/catalog/search/catalogproductofferings", headers=c._headers(), json=payload, timeout=30)
print('Status:', r.status_code)
data = r.json()
resp = data.get('CatalogProductOfferingsResponse', {})
refs = resp.get('ReferenceList', [])
print('ReferenceList type:', type(refs).__name__, 'len:', len(refs) if hasattr(refs, '__len__') else '-')
if isinstance(refs, list):
    for i, item in enumerate(refs[:8]):
        print('REF', i, type(item).__name__)
        if isinstance(item, dict):
            print(' keys:', list(item.keys()))
            print(' ', json.dumps(item, default=str)[:1500])
elif isinstance(refs, dict):
    for k, v in refs.items():
        print(k, type(v).__name__, len(v) if hasattr(v, '__len__') else v)
offs = resp.get('CatalogProductOfferings', {}).get('CatalogProductOffering', [])
if offs:
    o = offs[0]
    print()
    print('OFFERING FULL (trunc 4000):')
    print(json.dumps(o, default=str)[:4000])
print()
print('Result:', json.dumps(resp.get('Result'), default=str)[:1200])
