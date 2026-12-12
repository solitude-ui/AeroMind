# probe_tp.py - Live Travelport probe (manual debug): loads backend/app/api/.env, POSTs CatalogProductOfferings JFK->LHR via TravelportClient, prints raw response. Needs network+creds.

import sys
sys.path.insert(0, 'backend')
from dotenv import load_dotenv
load_dotenv('backend/app/api/.env')
from app.flight_services.travelport.client import TravelportClient
import requests, json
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
print('Status:', r.status_code, 'len:', len(r.text))
data = r.json()
resp = data.get('CatalogProductOfferingsResponse', {})
print('Response keys:', list(resp.keys()))
container = resp.get('CatalogProductOfferings', {})
print('Container type:', type(container).__name__)
if isinstance(container, dict):
    print('Container keys:', list(container.keys()))
    offs = container.get('CatalogProductOffering', [])
    print('Offerings list len:', len(offs) if isinstance(offs, list) else type(offs))
    if offs:
        o = offs[0]
        print('Offering[0] keys:', list(o.keys()))
        print('Offering[0] id/Identifier:', o.get('id'), str(o.get('Identifier'))[:120])
        print('Departure/Arrival:', o.get('Departure'), o.get('Arrival'))
        print('Brand:', str(o.get('Brand'))[:300])
        pbo = o.get('ProductBrandOptions', [])
        print('ProductBrandOptions type/len:', type(pbo).__name__, len(pbo) if isinstance(pbo, list) else '-')
        if pbo:
            print('PBO[0] keys:', list(pbo[0].keys()) if isinstance(pbo[0], dict) else type(pbo[0]))
            pboing = pbo[0].get('ProductBrandOffering', []) if isinstance(pbo[0], dict) else []
            print('ProductBrandOffering len:', len(pboing) if isinstance(pboing, list) else type(pboing))
            if pboing:
                print('PBOing[0] keys:', list(pboing[0].keys()))
                print('BestCombinablePrice:', json.dumps(pboing[0].get('BestCombinablePrice'), default=str)[:600])
        # other possible keys
        for k in o.keys():
            if k not in ('ProductBrandOptions','Brand'):
                print(' ', k, '=', str(o[k])[:250])
print()
print('ReferenceList keys:', list(resp.get('ReferenceList', {}).keys()) if isinstance(resp.get('ReferenceList'), dict) else type(resp.get('ReferenceList')))
ref = resp.get('ReferenceList', {})
if isinstance(ref, dict):
    for k,v in ref.items():
        print(k, type(v).__name__, len(v) if hasattr(v,'__len__') else v)
        if isinstance(v, list) and v:
            print('  [0] type', type(v[0]).__name__)
            if isinstance(v[0], dict):
                print('  [0] keys:', list(v[0].keys()))
                print('  [0]:', json.dumps(v[0], default=str)[:900])
        elif isinstance(v, dict):
            print('  keys:', list(v.keys())[:20])
            print('  ', json.dumps(v, default=str)[:900])
print()
print('Result:', json.dumps(resp.get('Result'), default=str)[:800])
