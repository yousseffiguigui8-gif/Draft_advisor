import sqlite3
import json
import logging
from typing import Optional
from db_config import DB_NAME

# --- Logging ---
logger = logging.getLogger("stats_calculator")

# Load the generic knowledge base for lookups
try:
    with open("knowledge_base.json", "r", encoding="utf-8") as f:
        KNOWLEDGE_BASE: dict = json.load(f)
except Exception:
    KNOWLEDGE_BASE = {}


def get_champion_name(champ_id: int) -> str:
    champ_data = KNOWLEDGE_BASE.get(str(champ_id))
    if champ_data:
        return champ_data.get("name", "Unknown Champion")
    return f"Champion {champ_id}"


def get_matchup_stats(ally_champ_id: int, enemy_champ_id: int) -> dict:
    """Analyzes the SQL Database for true Win Rate statistics of Ally vs Enemy."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT COUNT(*), SUM(win) 
        FROM matchups 
        WHERE champion_id = ? AND enemy_champion_id = ?
    """, (ally_champ_id, enemy_champ_id))

    row = cursor.fetchone()
    conn.close()

    total_matches: int = row[0] if row else 0
    total_wins: int = row[1] if row and row[1] is not None else 0

    if total_matches == 0:
        return {"win_rate": 0, "total_matches": 0, "message": "No high-elo match data available."}

    win_rate: float = (total_wins / total_matches) * 100

    return {
        "ally_name": get_champion_name(ally_champ_id),
        "enemy_name": get_champion_name(enemy_champ_id),
        "win_rate": round(win_rate, 2),
        "total_matches": total_matches,
        "message": f"Win Rate: {round(win_rate, 2)}% over {total_matches} tracked high-elo matches."
    }


def get_best_counter_for_enemy(enemy_champ_id: int, top_masteries: Optional[list[str]] = None) -> Optional[tuple]:
    """
    Finds the statistically best performing champion against a specific enemy.
    If top_masteries (list of champion names) are provided, ranks ONLY from that pool.
    """
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT champion_id, COUNT(*), SUM(win) 
        FROM matchups 
        WHERE enemy_champion_id = ?
        GROUP BY champion_id
        HAVING COUNT(*) > 1
    """, (enemy_champ_id,))

    rows = cursor.fetchall()
    conn.close()

    if not rows:
        return None

    best_matchups: list[tuple] = []
    for row in rows:
        champ_id: int = row[0]
        champ_name: str = get_champion_name(champ_id)

        if top_masteries and champ_name not in top_masteries:
            continue

        total_matches: int = row[1]
        wins: int = row[2]
        win_rate: float = (wins / total_matches) * 100
        best_matchups.append((champ_name, win_rate, total_matches))

    best_matchups.sort(key=lambda x: x[1], reverse=True)

    if not best_matchups:
        return None

    return best_matchups[0]


def get_duo_synergy(ally1_id: int, ally2_id: int) -> Optional[tuple]:
    """
    Finds the win rate of Ally 1 and Ally 2 when they are on the SAME team in the database.
    """
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT COUNT(c1.match_id), SUM(c1.win)
        FROM champion_stats c1
        JOIN champion_stats c2 ON c1.match_id = c2.match_id AND c1.win = c2.win
        WHERE c1.champion_id = ? AND c2.champion_id = ?
    """, (ally1_id, ally2_id))

    row = cursor.fetchone()
    conn.close()

    total_matches: int = row[0] if row else 0
    total_wins: int = row[1] if row and row[1] is not None else 0

    if total_matches == 0:
        return None

    win_rate: float = (total_wins / total_matches) * 100
    return (get_champion_name(ally1_id), get_champion_name(ally2_id), win_rate, total_matches)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    logger.info("Testing Matchup Query Engine...")
    stats = get_matchup_stats(103, 238)
    logger.info("Result: %s", stats)
