import asyncio
import json
import logging
from typing import Optional
import aiohttp

# --- Logging ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("live_monitor")

LIVE_DATA_URL = "https://127.0.0.1:2999/liveclientdata/allgamedata"
WEB_UI_ENDPOINT = "http://127.0.0.1:8000/api/live-event"


async def poll_live_client() -> None:
    known_levels: dict[str, int] = {}
    known_items: dict[str, set[str]] = {}

    logger.info("Live Telemetry Monitor started. Listening for game start on port 2999...")

    # We need a persistent aiohttp session for the duration of the monitor
    connector = aiohttp.TCPConnector(ssl=False)
    async with aiohttp.ClientSession(connector=connector) as session:
        while True:
            try:
                async with session.get(LIVE_DATA_URL, timeout=aiohttp.ClientTimeout(total=3)) as res:
                    if res.status == 200:
                        data: dict = await res.json()

                        # Fetch local player's team to correctly identify enemies
                        active_player_name: str = data.get("activePlayer", {}).get("summonerName", "")
                        active_team: str = "ORDER"  # fallback
                        if "allPlayers" in data:
                            for player in data["allPlayers"]:
                                if player["summonerName"] == active_player_name:
                                    active_team = player.get("team", "ORDER")
                                    break

                        # Check for active game data
                        if "allPlayers" in data:
                            for player in data["allPlayers"]:
                                name: str = player["summonerName"]
                                champion: str = player["championName"]
                                team: str = player.get("team", "")

                                # Only track Level Ups/Items for enemies
                                if team == active_team or team == "":
                                    continue

                                level: int = player.get("level", 1)

                                # 1. Level Up Warning
                                if name not in known_levels:
                                    known_levels[name] = level
                                elif level > known_levels[name]:
                                    known_levels[name] = level
                                    if level in [6, 11, 16]:
                                        msg = f"[GAME EVENT] {champion} has reached Level {level}!"
                                        logger.info(msg)
                                        await emit_to_ui(session, msg, "Orange" if level == 6 else "Yellow")

                                # 2. Item Spike Warning
                                items: list = player.get("items", [])
                                current_item_names: set[str] = set(i["displayName"] for i in items if i)

                                if name not in known_items:
                                    known_items[name] = current_item_names
                                else:
                                    new_items = current_item_names - known_items[name]
                                    if new_items:
                                        for item in new_items:
                                            if "Potion" not in item and "Ward" not in item and "Biscuit" not in item:
                                                msg = f"[ITEM SPIKE] {champion} purchased {item}!"
                                                logger.info(msg)
                                                await emit_to_ui(session, msg, "Orange")
                                        known_items[name] = current_item_names

                await asyncio.sleep(5)

            except aiohttp.ClientConnectorError:
                # The game is not running.
                await asyncio.sleep(10)
            except Exception as e:
                logger.warning("Monitor Warning: %s", e)
                await asyncio.sleep(5)


async def emit_to_ui(session: aiohttp.ClientSession, message: str, color: str = "Yellow") -> None:
    try:
        payload = {
            "type": "live_event",
            "message": message,
            "color": color
        }
        async with session.post(WEB_UI_ENDPOINT, json=payload, timeout=aiohttp.ClientTimeout(total=2)) as resp:
            pass
    except Exception:
        pass  # UI is offline


if __name__ == "__main__":
    asyncio.run(poll_live_client())
