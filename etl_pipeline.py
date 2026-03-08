import os
import sqlite3
import requests
import time
import json
import datetime
import logging
from typing import Optional
from dotenv import load_dotenv
from db_config import get_connection

# --- Logging ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("etl_pipeline")

load_dotenv()
RIOT_API_KEY: Optional[str] = os.getenv("RIOT_API_KEY")

if not RIOT_API_KEY or RIOT_API_KEY == "RGAPI-your-key-here":
    logger.critical("RIOT_API_KEY not found or is default. Set your real API Key in .env")
    exit(1)

# API Key Validation Logic
CACHE_FILE = "api_key_cache.json"


def check_api_key_expiry() -> None:
    try:
        if os.path.exists(CACHE_FILE):
            with open(CACHE_FILE, "r") as f:
                cache: dict = json.load(f)

            cached_key = cache.get("key")
            timestamp = cache.get("timestamp")

            if cached_key == RIOT_API_KEY and timestamp:
                last_used = datetime.datetime.fromisoformat(timestamp)
                hours_since: float = (datetime.datetime.now() - last_used).total_seconds() / 3600

                if hours_since > 23:
                    logger.warning("Your Riot API Key is likely expired! (Older than 24h)")
                    logger.warning("Please grab a new one from https://developer.riotgames.com")

        # Cache current key
        with open(CACHE_FILE, "w") as f:
            json.dump({
                "key": RIOT_API_KEY,
                "timestamp": datetime.datetime.now().isoformat()
            }, f)
    except Exception:
        pass


check_api_key_expiry()

HEADERS = {
    "X-Riot-Token": RIOT_API_KEY
}

# Use EUW1 for player lookups, EUROPE for match lookups (Riot API routing rules)
REGION_V4 = "euw1"
REGION_V5 = "europe"


def fetch_challenger_league() -> list[dict]:
    """Extract: Gets the top players currently in Challenger."""
    logger.info("Fetching Challenger League players...")
    url = f"https://{REGION_V4}.api.riotgames.com/lol/league/v4/challengerleagues/by-queue/RANKED_SOLO_5x5"
    res = requests.get(url, headers=HEADERS)
    if res.status_code != 200:
        logger.error("Failed to fetch challengers. Code: %d — %s", res.status_code, res.text)
        return []

    entries: list = res.json().get('entries', [])
    logger.info("Found %d Challenger players.", len(entries))
    return entries


def fetch_puuid_by_summoner_id(summoner_id: str) -> Optional[str]:
    """Extract: Convert summonerId to PUUID, needed for Match V5 API."""
    url = f"https://{REGION_V4}.api.riotgames.com/lol/summoner/v4/summoners/{summoner_id}"
    res = requests.get(url, headers=HEADERS)
    if res.status_code == 200:
        return res.json().get('puuid')
    return None


def fetch_player_matches(puuid: str, count: int = 5) -> list[str]:
    """Extract: Gets the recent match IDs for a specific player."""
    url = f"https://{REGION_V5}.api.riotgames.com/lol/match/v5/matches/by-puuid/{puuid}/ids?queue=420&start=0&count={count}"
    res = requests.get(url, headers=HEADERS)
    if res.status_code == 200:
        return res.json()
    return []


def fetch_match_data(match_id: str) -> Optional[dict]:
    """Extract: Downloads the massive Match JSON payload."""
    url = f"https://{REGION_V5}.api.riotgames.com/lol/match/v5/matches/{match_id}"
    res = requests.get(url, headers=HEADERS)
    if res.status_code == 200:
        return res.json()
    elif res.status_code == 429:
        logger.warning("Rate limited! Waiting 10 seconds...")
        time.sleep(10)
        return fetch_match_data(match_id)  # Retry
    return None


def process_match(match_id: str, match_data: dict, conn: sqlite3.Connection) -> None:
    """Transform & Load: Parses the match and saves stats to SQLite DB."""
    if 'info' not in match_data:
        return

    cursor = conn.cursor()
    cursor.execute("SELECT match_id FROM processed_matches WHERE match_id=?", (match_id,))
    if cursor.fetchone():
        logger.info("Skipping %s (Already processed)", match_id)
        return

    logger.info("Processing Match: %s", match_id)
    participants: list = match_data['info']['participants']

    team_100 = [p for p in participants if p['teamId'] == 100]
    team_200 = [p for p in participants if p['teamId'] == 200]

    for p in participants:
        c_id: int = p['championId']
        win: bool = p['win']

        cursor.execute(
            "INSERT INTO champion_stats (match_id, champion_id, win, kills, deaths, assists) VALUES (?, ?, ?, ?, ?, ?)",
            (match_id, c_id, win, p['kills'], p['deaths'], p['assists'])
        )

        items = [p['item0'], p['item1'], p['item2'], p['item3'], p['item4'], p['item5']]
        for i_id in items:
            if i_id != 0:
                cursor.execute(
                    "INSERT INTO champion_items (match_id, champion_id, item_id, win) VALUES (?, ?, ?, ?)",
                    (match_id, c_id, i_id, win)
                )

        enemies = team_200 if p['teamId'] == 100 else team_100
        for e in enemies:
            enemy_c_id: int = e['championId']
            cursor.execute(
                "INSERT INTO matchups (match_id, champion_id, enemy_champion_id, win) VALUES (?, ?, ?, ?)",
                (match_id, c_id, enemy_c_id, win)
            )

    cursor.execute("INSERT INTO processed_matches (match_id) VALUES (?)", (match_id,))
    conn.commit()


def run_pipeline() -> None:
    conn = get_connection()
    challengers = fetch_challenger_league()

    test_batch = challengers[:5]

    for player in test_batch:
        sum_id: str = player['summonerId']
        logger.info("Analyzing Player: %s (ID: %s)", player['summonerName'], sum_id)

        puuid = fetch_puuid_by_summoner_id(sum_id)
        if puuid:
            match_ids = fetch_player_matches(puuid, count=5)
            for m_id in match_ids:
                data = fetch_match_data(m_id)
                if data:
                    process_match(m_id, data, conn)
                time.sleep(1.2)

    conn.close()
    logger.info("ETL Pipeline Run Complete! Local SQL Database updated.")


if __name__ == "__main__":
    run_pipeline()
