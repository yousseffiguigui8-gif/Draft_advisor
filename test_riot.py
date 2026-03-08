import os
import requests
from dotenv import load_dotenv

load_dotenv()
RIOT_API_KEY = os.getenv("RIOT_API_KEY")

print(f"Loaded Key: {RIOT_API_KEY[:10]}...{RIOT_API_KEY[-4:]}")

url = f"https://euw1.api.riotgames.com/lol/status/v4/platform-data?api_key={RIOT_API_KEY}"

print(f"Requesting: {url.replace(RIOT_API_KEY, 'REDACTED')}")
res = requests.get(url)
print(f"Status: {res.status_code}")
print(f"Response: {res.text}")
