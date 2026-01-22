from sentence_transformers import SentenceTransformer
from typing import List
import numpy as np

# Use a fast, high-quality model
MODEL_NAME = "all-MiniLM-L6-v2"

model = SentenceTransformer(MODEL_NAME)

def chunk_text(text: str, chunk_size: int = 400, overlap: int = 50) -> List[str]:
    words = text.split()
    chunks = []
    i = 0
    while i < len(words):
        chunk = " ".join(words[i:i + chunk_size])
        chunks.append(chunk)
        i += chunk_size - overlap
    return chunks

def embed_texts(texts: List[str]) -> np.ndarray:
    return model.encode(texts, batch_size=32, show_progress_bar=False, normalize_embeddings=True)