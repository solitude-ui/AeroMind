import os, requests
from dotenv import load_dotenv
load_dotenv('backend/app/api/.env')
api_key = os.getenv('AVIATIONSTACK_API_KEY')
print('API Key:', api_key)
url = 'http://api.aviationstack.com/v1/flights'
params = {'access_key': api_key, 'limit': 1}
r = requests.get(url, params=params, timeout=10)
print('Status code:', r.status_code)
print('Response text:', r.text[:300])
