import asyncio
import json
import logging
import stats_calculator
import advisor

# Configure logging
logging.basicConfig(level=logging.INFO)

async def test_advise_against():
    print("--- Testing Stats Engine Integration in advisor.py ---\n")
    
    # Mock some masteries that overlap with our data generator
    advisor.TOP_MASTERIES = ["Ahri", "Lee Sin", "Malzahar"]
    print(f"Top Masteries set to: {advisor.TOP_MASTERIES}")

    # Mock an enemy champion (e.g. Zed id 238)
    # The knowledge base would normally provide this
    enemy_champ_data = {
         "id": 238,
         "name": "Zed",
         "abilities": "Q: Razor Shuriken | W: Living Shadow | E: Shadow Slash | R: Death Mark - Zed becomes untargetable and dashes to target champion, marking them. After 3 seconds, the mark triggers, dealing a percentage of all damage Zed dealt to the target while the mark was active.",
    }
    
    # Mock ally champions
    # E.g. Ahri mid, Lee Sin jungle
    ally_champs = [
        {"name": "Ahri", "display_name": "Ahri (Mid)", "id": 103, "role": "Middle"},
        {"name": "Lee Sin", "display_name": "Lee Sin (Jungle)", "id": 64, "role": "Jungle"}
    ]
    
    print("\n--- Triggering advise_against ---")
    
    try:
        # Run the advisor function (it prints the output internally)
        await advisor.advise_against(enemy_champ_data, ally_champs)
    except Exception as e:
        print(f"Error during test: {e}")

if __name__ == "__main__":
    asyncio.run(test_advise_against())
