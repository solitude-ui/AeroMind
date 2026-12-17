import os
import requests
from dotenv import load_dotenv

#for api use these variables
#GEMINI_API_KEY--->LLM API
#AVIATIONSTACK_API_KEY--->Flight API
#SUPABASE_KEY--->Database API

#For fast api --pip install fastapi uvicorn httpx pydantic

def list_gemini_models():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("Gemini: Missing GEMINI_API_KEY")
        return

    url = "https://generativelanguage.googleapis.com/v1beta/models"
    r = requests.get(url, params={"key": api_key}, timeout=10)
    print("List models status:", r.status_code)
    if r.status_code == 200:
        for m in r.json().get("models", []):
            if "generateContent" in m.get("supportedGenerationMethods", []):
                print(" -", m.get("name"))
    else:
        print("List models response:", r.text)

def check_gemini(model_name: str = "gemini-3.5-flash-lite"):
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("Gemini: Missing GEMINI_API_KEY")
        return

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
    headers = {"Content-Type": "application/json"}
    payload = {"contents": [{"role": "user", "parts": [{"text": "Hello"}]}]}

    try:
        r = requests.post(f"{url}?key={api_key}", json=payload, headers=headers, timeout=10)
        print("Gemini status:", r.status_code)
        if r.status_code != 200:
            print("Gemini response:", r.text)
    except requests.RequestException as e:
        print("Gemini error:", e)


# def check_amadeus():
#     client_id = os.getenv("AMADEUS_CLIENT_ID")
#     client_secret = os.getenv("AMADEUS_CLIENT_SECRET")
#     if not (client_id and client_secret):
#         print("Amadeus: Missing AMADEUS_CLIENT_ID or AMADEUS_CLIENT_SECRET")
#         return

#     url = "https://test.api.amadeus.com/v1/security/oauth2/token"
#     headers = {"Content-Type": "application/x-www-form-urlencoded"}
#     data = {
#         "grant_type": "client_credentials",
#         "client_id": client_id,
#         "client_secret": client_secret,
#     }

#     try:
#         r = requests.post(url, headers=headers, data=data, timeout=10)
#         print("Amadeus status:", r.status_code)
#     except requests.RequestException as e:
#         print("Amadeus error:", e)


def check_aviationstack():
    api_key = os.getenv("AVIATIONSTACK_API_KEY")
    if not api_key:
        print("Aviationstack: Missing AVIATIONSTACK_API_KEY")
        return

    # Note: Free tier on Aviationstack typically requires HTTP rather than HTTPS
    url = "http://api.aviationstack.com/v1/flights"
    params = {"access_key": api_key, "limit": 1}

    try:
        r = requests.get(url, params=params, timeout=10)
        print("Aviationstack status:", r.status_code)
    except requests.RequestException as e:
        print("Aviationstack error:", e)


def check_supabase():
    supabase_url = os.getenv("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_KEY")
    table_name = os.getenv("SUPABASE_TEST_TABLE", "users")
    if not (supabase_url and supabase_key):
        print("Supabase: Missing SUPABASE_URL or SUPABASE_KEY")
        return

    url = f"{supabase_url.rstrip('/')}/rest/v1/{table_name}"
    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
    }
    params = {"select": "*", "limit": 1}

    try:
        r = requests.get(url, headers=headers, params=params, timeout=10)
        print("Supabase status:", r.status_code)
        if r.status_code != 200:
            print("Supabase response:", r.text)
    except requests.RequestException as e:
        print("Supabase error:", e)


if __name__ == "__main__":
    load_dotenv()
    list_gemini_models()
    check_gemini()

    #check_amadeus()
    check_aviationstack()
    check_supabase()