import json
import logging
import chromadb
from sentence_transformers import SentenceTransformer

# --- Logging ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("build_vector_db")

# 1. Initialize ChromaDB (Persistent storage on disk)
client = chromadb.PersistentClient(path="./chroma_db")

# Create or get a collection (like a SQL table)
collection = client.get_or_create_collection(name="champion_guides")

# 2. Load the embedding model (transforms English text into a mathematical vector)
# We use all-MiniLM-L6-v2 because it's only 80MB. Forcing CPU to avoid PyTorch CUDA architecture mismatches on new RTX gpus.
logger.info("Loading Embedding Model...")
model = SentenceTransformer('all-MiniLM-L6-v2', device='cpu')

# 3. Create a Mock Dataset of "Human Strategies" scraped from Reddit/Mobafire
mock_guides: list[dict] = [
    {
        "id": "guide_zed_1",
        "champion": "Zed",
        "text": "When fighting Zed as an immobile mage like Syndra or Orianna, absolutely rush Zhonya's Hourglass. Also, his W (shadow) has a 20 second cooldown at rank 1. When he uses it, you have a 20 second window to walk up and bully him off the wave."
    },
    {
        "id": "guide_zed_2",
        "champion": "Zed",
        "text": "Zed always appears BEHIND your champion when he comes out of his Death Mark (R). If you are playing Ahri, aim your Charm (E) backwards precisely as the X appears on your champion to guarantee a hit."
    },
    {
        "id": "guide_yasuo_1",
        "champion": "Yasuo",
        "text": "Yasuo's Windwall has a massive 30-second cooldown early game. Bait it out with a low mana spell, then all-in him while it's down. Play bruisers like Renekton mid into him to ignore his wall entirely."
    },
    {
        "id": "guide_malzahar_1",
        "champion": "Malzahar",
        "text": "Malzahar's entire combo relies on his ultimate lockdown. Buying Quicksilver Sash (QSS) completely negates his threat. Tell your ADC to build this 2nd item."
    }
]

logger.info("Embedding guides and storing in ChromaDB...")

# 4. Insert data into Vector Database
for guide in mock_guides:
    # Generate the math vector
    vector: list[float] = model.encode(guide["text"]).tolist()

    # Store it
    collection.upsert(
        documents=[guide["text"]],
        metadatas=[{"champion": guide["champion"]}],
        ids=[guide["id"]],
        embeddings=[vector]
    )

logger.info("Successfully loaded %d high-elo guides into the semantic database!", collection.count())
