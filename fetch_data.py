import requests
import json
import re

def clean_html(raw_html):
    # This regex removes all the messy <br> and <font> tags from Riot's text
    cleanr = re.compile('<.*?>')
    return re.sub(cleanr, '', raw_html)

def update_champion_knowledge():
    print("Fetching latest patch version...")
    versions_url = "https://ddragon.leagueoflegends.com/api/versions.json"
    version = requests.get(versions_url).json()[0]
    print(f"Latest Patch Detected: {version}")

    data_url = f"https://ddragon.leagueoflegends.com/cdn/{version}/data/en_US/championFull.json"
    print("Downloading full champion data with descriptions...")
    full_data = requests.get(data_url).json()['data']
    knowledge_base = {
        "metadata": {
            "patch_version": version
        }
    }
    for name, details in full_data.items():
        spells = []
        
        # 1. Grab the Passive description
        passive_name = details['passive']['name']
        passive_desc = clean_html(details['passive']['description'])
        spells.append(f"Passive ({passive_name}): {passive_desc}")
        
        # 2. Grab the Q, W, E, R descriptions
        hotkeys = ["Q", "W", "E", "R"]
        for i, s in enumerate(details['spells']):
            clean_desc = clean_html(s['description'])
            key = hotkeys[i] if i < len(hotkeys) else f"Spell {i+1}"
            spells.append(f"{key} ({s['name']}): {clean_desc}")

        # Use the numeric champion ID as the key for reliable LCU lookups
        champ_id = details['key']
        knowledge_base[champ_id] = {
            "id": name, # The string ID used for Data Dragon images (e.g. AurelionSol)
            "name": details['name'],
            "title": details['title'],
            "abilities": " | ".join(spells)
        }
    
    with open("knowledge_base.json", "w", encoding="utf-8") as f:
        json.dump(knowledge_base, f, indent=4)
    
    print("Knowledge Base Updated! The AI is now fully educated.")

if __name__ == "__main__":
    update_champion_knowledge()