import sqlite3
import os

DB_NAME = "stats.db"

def init_db():
    print(f"Initializing database: {DB_NAME}")
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # Table to track which matches we have already processed so we don't duplicate efforts
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS processed_matches (
            match_id TEXT PRIMARY KEY,
            processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Table to store individual champion performances in a match (for calculating overall win rates)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS champion_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            match_id TEXT,
            champion_id INTEGER,
            win BOOLEAN,
            kills INTEGER,
            deaths INTEGER,
            assists INTEGER,
            FOREIGN KEY(match_id) REFERENCES processed_matches(match_id)
        )
    """)

    # The most important table: Champion A vs Champion B
    # We will use this to directly query win conditions in the LLM RAG prompt
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS matchups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            match_id TEXT,
            champion_id INTEGER,
            enemy_champion_id INTEGER,
            win BOOLEAN,
            FOREIGN KEY(match_id) REFERENCES processed_matches(match_id)
        )
    """)

    # Table to store popular items built by a champion (to feed into the RAG prompt)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS champion_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            match_id TEXT,
            champion_id INTEGER,
            item_id INTEGER,
            win BOOLEAN,
            FOREIGN KEY(match_id) REFERENCES processed_matches(match_id)
        )
    """)

    conn.commit()
    conn.close()
    print("Database schema successfully created!")

def get_connection():
    return sqlite3.connect(DB_NAME)

if __name__ == "__main__":
    init_db()
