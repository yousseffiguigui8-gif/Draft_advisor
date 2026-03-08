import requests
import time

payloads = [
    {
        "type": "advice",
        "enemy_name": "Yasuo", 
        "advice": "1. Macro Focus: Yasuo wants to hit his 0/10 power spike and knock up multiple targets.\n2. Missing Synergy: Your team currently lacks targeted hard crowd control.\n3. Counter: Pick point-and-click CC like Malzahar or Pantheon.",
        "image_id": "Yasuo",
        "patch_version": "14.1.1",
        "threat_level": "Extreme"
    },
    {
        "type": "advice",
        "enemy_name": "Zed", 
        "advice": "1. Macro Focus: Zed wants to blow up a squishy target and split push.\n2. Missing Synergy: Your team currently lacks peel for your ADC.\n3. Counter: Draft Lulu or build Zhonya's/Guardian Angel.",
        "image_id": "Zed",
        "patch_version": "14.1.1",
        "threat_level": "High"
    },
    {
        "type": "advice",
        "enemy_name": "Yuumi", 
        "advice": "1. Macro Focus: Yuumi wants to attach to a bruiser and make them unkillable.\n2. Missing Synergy: Your team currently lacks anti-heal.\n3. Counter: Buy Executioner's Calling early.",
        "image_id": "Yuumi",
        "patch_version": "14.1.1",
        "threat_level": "Low"
    }
]

ally_payload = {
    "type": "ally_update",
    "patch_version": "14.1.1",
    "allies": [
        {"name": "Ahri", "role": "Mid", "image_id": "Ahri"},
        {"name": "Lee Sin", "role": "Jungle", "image_id": "LeeSin"}
    ]
}

print("Sending mock V4 Ally Update to the Web UI...")
try:
    res = requests.post("http://127.0.0.1:8000/api/ally-update", json=ally_payload)
    print(f"Sent Ally Update -> Status: {res.status_code}")
except Exception as e:
    print(f"Failed to send: {e}")

time.sleep(1)

print("\nSending mock V4 advice to the Web UI...")
for p in payloads:
    try:
        res = requests.post("http://127.0.0.1:8000/api/advice", json=p)
        print(f"Sent {p['enemy_name']} -> Status: {res.status_code}")
    except Exception as e:
        print(f"Failed to send: {e}")
    time.sleep(2)
    
print("Done sending mock payloads.")
