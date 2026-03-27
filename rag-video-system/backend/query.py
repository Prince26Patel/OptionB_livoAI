import logging
from supabase import create_client
from .config import SUPABASE_URL, SUPABASE_KEY

logger = logging.getLogger(__name__)

logger.info("[SUPABASE] Initializing Supabase client...")
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
logger.info("[SUPABASE] Supabase client initialized!")

def vector_search(embedding: list[float], top_k: int = 5) -> list[dict]:
    """
    Search for similar chunks using vector similarity
    
    Args:
        embedding: Query embedding vector
        top_k: Number of top results to return
    
    Returns:
        List of matching chunks with similarity scores
    """
    try:
        logger.info(f"[SEARCH] Calling RPC 'match_chunks' with embedding size: {len(embedding)}, top_k: {top_k}")
        results = supabase.rpc(
            "match_chunks",
            {
                "query_embedding": embedding,
                "match_count": top_k
            }
        ).execute()
        
        logger.info(f"[SEARCH] RPC response received")
        logger.info(f"[SEARCH] Results data type: {type(results.data)}")
        logger.info(f"[SEARCH] Results data: {results.data}")
        
        if results.data:
            logger.info(f"[SEARCH] Found {len(results.data)} chunks")
            return results.data
        else:
            logger.warning(f"[SEARCH] No results returned from RPC")
            return []
    except Exception as e:
        logger.error(f"[SEARCH] Error during vector search: {str(e)}", exc_info=True)
        return []

def get_all_chunks(limit: int = 100) -> list[dict]:
    """Get all chunks from the database for debugging"""
    try:
        logger.info(f"[QUERY] Fetching all chunks from 'video_chunks' table (limit: {limit})")
        results = supabase.table("video_chunks").select("*").limit(limit).execute()
        logger.info(f"[QUERY] Fetched {len(results.data) if results.data else 0} chunks")
        return results.data if results.data else []
    except Exception as e:
        logger.error(f"[QUERY] Error fetching chunks: {e}", exc_info=True)
        return []

def delete_all_chunks() -> None:
    """Delete all chunks from the database (for testing/reset)"""
    try:
        supabase.table("video_chunks").delete().neq("id", "00000000-0000-0000-0000-000000000000").execute()
        print("All chunks deleted")
    except Exception as e:
        print(f"Error deleting chunks: {e}")
