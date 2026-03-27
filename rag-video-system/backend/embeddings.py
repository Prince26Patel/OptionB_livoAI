import logging
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

logger.info("[EMBED] Loading SentenceTransformer model...")
model = SentenceTransformer('all-MiniLM-L6-v2')
logger.info("[EMBED] SentenceTransformer model loaded successfully!")

def embed(text: str) -> list[float]:
    """Generate embeddings using local Sentence Transformer model"""
    try:
        logger.debug(f"[EMBED] Generating embedding for text length: {len(text)}")
        embedding = model.encode(text, convert_to_tensor=False)
        result = embedding.tolist()
        logger.debug(f"[EMBED] Embedding generated, vector size: {len(result)}")
        return result
    except Exception as e:
        logger.error(f"[EMBED] Error generating embedding: {e}", exc_info=True)
        raise

def batch_embed(texts: list[str]) -> list[list[float]]:
    """Generate embeddings for multiple texts"""
    try:
        embeddings = model.encode(texts, convert_to_tensor=False)
        return [emb.tolist() for emb in embeddings]
    except Exception as e:
        print(f"Error batch embedding: {e}")
        raise
