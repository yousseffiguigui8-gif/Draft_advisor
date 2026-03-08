from lcu_driver import Connector
import json
import os
import aiohttp
import asyncio
import re
import logging
from dataclasses import dataclass, field
from typing import Optional
import stats_calculator
import chromadb
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv

# --- Logging ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("advisor")

LM_STUDIO_URL = "http://127.0.0.1:1234/v1/chat/completions"

# --- State Container ---
@dataclass
class AdvisorState:
    already_checked: set = field(default_factory=set)
    summoner_id: Optional[int] = None
    top_masteries: list[str] = field(default_factory=list)

state = AdvisorState()

# --- Knowledge Base ---
if os.path.exists("knowledge_base.json"):
    with open("knowledge_base.json", "r", encoding="utf-8") as f:
        KNOWLEDGE_BASE: dict = json.load(f)
else:
    logger.warning("knowledge_base.json not found! Run fetch_data.py first.")
    KNOWLEDGE_BASE = {}

# --- NLP Database Setup ---
try:
    chroma_client = chromadb.PersistentClient(path="./chroma_db")
    guide_collection = chroma_client.get_collection(name="champion_guides")
    embedding_model = SentenceTransformer('all-MiniLM-L6-v2', device='cpu')
    logger.info("Semantic NLP Engine Online.")
except Exception as e:
    guide_collection = None
    embedding_model = None
    logger.warning("NLP Vector Database offline. Run build_vector_db.py first. (%s)", e)

connector = Connector()


async def advise_against(champ_data: dict, ally_champs: Optional[list[dict]] = None) -> None:
    enemy_name: str = champ_data.get('name', 'Unknown')
    enemy_id: int = champ_data.get('id', 0)
    logger.info("Retrieving true data for enemy %s...", enemy_name)

    abilities_text: str = champ_data.get('abilities', '')
    if abilities_text:
        if len(abilities_text) > 2000:
            last_pipe = abilities_text.rfind(" | ", 0, 2000)
            if last_pipe != -1:
                context = f"Abilities: {abilities_text[:last_pipe]}..."
            else:
                context = f"Abilities: {abilities_text[:2000]}..."
        else:
            context = f"Abilities: {abilities_text}"
    else:
        context = "No specific data found."

    stats_context: str = ""
    ally_names: list[str] = []
    if ally_champs:
        for ally in ally_champs:
            ally_names.append(ally['display_name'])
            matchup_stats = stats_calculator.get_matchup_stats(ally['id'], enemy_id)
            if matchup_stats['total_matches'] > 0:
                stats_context += f"    - {ally['name']}: {matchup_stats['win_rate']}% Win Rate over {matchup_stats['total_matches']} high-elo matches.\n"

        # Check for obvious Duo Synergies (e.g., Mid / Jungle)
        jungle_id = next((a['id'] for a in ally_champs if a.get('role') == 'Jungle'), None)
        mid_id = next((a['id'] for a in ally_champs if a.get('role') in ('Middle', 'Mid')), None)
        if jungle_id and mid_id:
            duo_stats = stats_calculator.get_duo_synergy(jungle_id, mid_id)
            if duo_stats:
                stats_context += f"    - DUO SYNERGY: Mid/Jungle ({duo_stats[0]} + {duo_stats[1]}) has a {round(duo_stats[2], 1)}% Win Rate when drafted together ({duo_stats[3]} matches).\n"

        ally_context = f"Your current ally team composition is:\n- " + "\n- ".join(ally_names)
    else:
        ally_context = "Your ally team currently has no champions locked in."

    mastery_context: str = ""
    suggested_counter_from_db: Optional[str] = None
    if state.top_masteries:
        best_counter = stats_calculator.get_best_counter_for_enemy(enemy_id, top_masteries=state.top_masteries)

        if best_counter:
            suggested_counter_from_db = best_counter[0]
            mastery_context = f"\n    YOUR TOP MASTERIES (Pick one of these for the suggested counter):\n    - " + "\n    - ".join(state.top_masteries)
            stats_context += f"\n    DATABASE HIGHLIGHT: Out of your masteries, {best_counter[0]} has the highest true win rate ({round(best_counter[1], 1)}% over {best_counter[2]} matches) against {enemy_name}."
        else:
            mastery_context = f"\n    YOUR TOP MASTERIES (Pick one of these for the suggested counter):\n    - " + "\n    - ".join(state.top_masteries)

    # NLP Semantic Search against ChromaDB
    semantic_context: str = "No specific pro guides found for this matchup."
    if guide_collection and embedding_model:
        try:
            query_text = f"How to counter {enemy_name} mid or teamfight"
            query_vector = embedding_model.encode(query_text).tolist()

            try:
                results = guide_collection.query(
                    query_embeddings=[query_vector],
                    n_results=2,
                    where={"champion": enemy_name}
                )
            except Exception:
                results = guide_collection.query(
                    query_embeddings=[query_vector],
                    n_results=2
                )

            if results and results.get('documents') and results['documents'][0]:
                semantic_context = "\n    - " + "\n    - ".join(results['documents'][0])
        except Exception:
            pass

    rag_prompt: str = f"""
    ENEMY CHAMPION: {enemy_name}
    ENEMY ABILITIES: {context}
    HUMAN STRATEGY GUIDES (Mobafire/Reddit): {semantic_context}
    YOUR ALLIES: {ally_context}{mastery_context}
    TRUE MATCHUP STATS AGAINST THIS ENEMY:{stats_context}

    Based ONLY on the abilities and TRUE MATCHUP STATS above, write a 3-point tactical brief.
    Format exactly like this:
    • Macro Focus: [1 sentence analyzing the enemy's main damage source or win condition]
    • Ally Synergy: [1 sentence suggesting how the current ally team should play against them, mentioning any notably high or low observed win rates]
    • Counter Strategy: [1 sentence recommending the specific STATS (e.g., Armor/Magic Resist) or ITEM CLASSES (e.g., Anti-heal/Shield-reaver) needed]
    
    Finally, on a new line in the format, output literally: "Threat Level: [Low/Medium/High/Extreme]" based on how dangerous they are to your specific ally squad based on stats.
    Then, on the very next line, output literally (if top masteries provided): "Suggested Counter: [Name of ONE of your top masteries, prioritizing the DATABASE HIGHLIGHT if available] - [Brief 1 sentence reason why]"
    """

    asyncio.create_task(query_llm_and_push(rag_prompt, enemy_name, champ_data))


async def query_llm_and_push(prompt: str, enemy_name: str, champ_data: dict) -> None:
    data = {
        "model": "qwen2.5-14b-instruct",
        "messages": [
            {
                "role": "system",
                "content": "You are a strict, robotic data analyzer. Refer to champions by their role/class where possible, but you may use names if necessary. Only discuss game mechanics, stats, item effects, and classes."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        "temperature": 0.0
    }

    logger.info("Analyzing macro counter-strategy via [LOCAL LM STUDIO]...")

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(LM_STUDIO_URL, json=data) as response:
                if response.status == 200:
                    response_json = await response.json()
                    answer: str = response_json['choices'][0]['message']['content']
                    logger.info("DRAFT ADVISOR: %s", answer)

                    # Parse Threat Level
                    threat_level: str = "Medium"
                    threat_match = re.search(r"Threat Level:\s*([a-zA-Z]+)", answer, re.IGNORECASE)
                    if threat_match:
                        threat_level = threat_match.group(1).capitalize()
                        answer = re.sub(r"Threat Level:\s*[a-zA-Z]+", "", answer, flags=re.IGNORECASE).strip()

                    # Parse Suggested Counter
                    suggested_counter: str = ""
                    counter_match = re.search(r"Suggested Counter:\s*(.*)", answer, re.IGNORECASE)
                    if counter_match:
                        suggested_counter = counter_match.group(1).strip()
                        answer = re.sub(r"Suggested Counter:\s*.*", "", answer, flags=re.IGNORECASE).strip()

                    # Push the advice to the local Web UI Dashboard
                    ui_payload = {
                        "type": "advice",
                        "enemy_name": enemy_name,
                        "advice": answer,
                        "image_id": champ_data.get('id', 'Unknown'),
                        "patch_version": KNOWLEDGE_BASE.get('metadata', {}).get('patch_version', '14.1.1'),
                        "threat_level": threat_level,
                        "suggested_counter": suggested_counter
                    }
                    try:
                        async with session.post("http://127.0.0.1:8000/api/advice", json=ui_payload) as ui_res:
                            pass
                    except Exception as ui_err:
                        logger.warning("Could not push advice to Web UI. Is web_ui.py running? (%s)", ui_err)

                else:
                    error_text = await response.text()
                    logger.error("AI Server responded with status %d: %s", response.status, error_text)
    except Exception as e:
        logger.error("Could not reach LM Studio: %s", e)


@connector.ready
async def connect(connection) -> None:
    logger.info("Connected to League Client! Fetching Summoner Data...")

    try:
        summoner_res = await connection.request('get', '/lol-summoner/v1/current-summoner')
        if summoner_res.status == 200:
            summoner_data = await summoner_res.json()
            state.summoner_id = summoner_data.get('summonerId')
            logger.info("Logged in as: %s (ID: %s)", summoner_data.get('displayName'), state.summoner_id)

            mastery_res = await connection.request('get', f'/lol-collections/v1/inventories/{state.summoner_id}/champion-mastery')
            if mastery_res.status == 200:
                mastery_data = await mastery_res.json()
                top_10 = sorted(mastery_data, key=lambda x: x.get('championPoints', 0), reverse=True)[:10]

                for m in top_10:
                    champ_id = str(m.get('championId'))
                    if champ_id in KNOWLEDGE_BASE:
                        state.top_masteries.append(KNOWLEDGE_BASE[champ_id]['name'])

                if state.top_masteries:
                    logger.info("Top Masteries loaded: %s", ', '.join(state.top_masteries))
                else:
                    logger.info("No champion masteries found.")
            else:
                logger.warning("Failed to fetch mastery data.")
        else:
            logger.warning("Failed to fetch summoner data.")

    except Exception as e:
        logger.error("Error fetching player data: %s", e)

    logger.info("Waiting for an enemy to lock in...")


@connector.ws.register('/lol-champ-select/v1/session', event_types=('CREATE',))
async def champ_select_start(connection, event) -> None:
    state.already_checked.clear()
    logger.info("New Champ Select Session Started. Cleared warned enemies.")


@connector.ws.register('/lol-champ-select/v1/session', event_types=('UPDATE',))
async def champ_select(connection, event) -> None:
    their_team: list = event.data.get('theirTeam', [])
    my_team: list = event.data.get('myTeam', [])

    ally_champs: list[dict] = []
    ally_data: list[dict] = []

    for p in my_team:
        champ_id: int = p.get('championId', 0)
        if champ_id != 0:
            champ_data_k = KNOWLEDGE_BASE.get(str(champ_id), {})
            champ_name: str = champ_data_k.get('name', 'Unknown')
            image_id: str = champ_data_k.get('id', 'Unknown')
            role: str = p.get('assignedPosition', '')
            if not role:
                role = "Swap/Flex"
            ally_champs.append({
                "display_name": f"{champ_name} ({role})",
                "name": champ_name,
                "id": champ_id,
                "role": role
            })
            ally_data.append({
                "name": champ_name,
                "role": role,
                "image_id": image_id
            })

    # Send ally payload to UI continuously
    try:
        if ally_data:
            ally_payload = {
                "type": "ally_update",
                "allies": ally_data,
                "patch_version": KNOWLEDGE_BASE.get('metadata', {}).get('patch_version', '14.1.1')
            }

            async def push_allies() -> None:
                async with aiohttp.ClientSession() as session:
                    await session.post("http://127.0.0.1:8000/api/ally-update", json=ally_payload)
            asyncio.create_task(push_allies())
    except Exception as e:
        logger.error("Error pushing allies to UI: %s", e)

    for player in their_team:
        champ_id = player.get('championId', 0)

        if champ_id != 0 and champ_id not in state.already_checked:
            state.already_checked.add(champ_id)

            champ_data = KNOWLEDGE_BASE.get(str(champ_id))
            if champ_data:
                enemy_name = champ_data.get('name', 'Unknown')
                logger.info("ALERT: Enemy locked in: %s!", enemy_name)
                asyncio.create_task(advise_against(champ_data, ally_champs))
            else:
                logger.warning("Unknown enemy locked in (ID: %d)! Run fetch_data.py to update the AI's knowledge base.", champ_id)

if __name__ == "__main__":
    connector.start()