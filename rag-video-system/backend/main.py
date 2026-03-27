import logging
from typing import Optional
from transformers import AutoTokenizer, AutoModelForCausalLM
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from .embeddings import embed
from .query import vector_search
from .ingest import ingest_video
from .config import HF_MODEL_NAME, FRONTEND_URL

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Model will be loaded on first use (lazy loading)
lm_model = None
lm_tokenizer = None

def get_model():
    """Lazy load the Hugging Face model on first use"""
    global lm_model, lm_tokenizer
    if lm_model is None:
        logger.info(f"[MODEL] Loading Hugging Face model: {HF_MODEL_NAME}...")
        lm_tokenizer = AutoTokenizer.from_pretrained(HF_MODEL_NAME)
        lm_model = AutoModelForCausalLM.from_pretrained(HF_MODEL_NAME)
        logger.info("[MODEL] Model loaded successfully!")
    return lm_model, lm_tokenizer

app = FastAPI(title="RAG Video System", version="1.0.0")

# CORS configuration for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_URL, "http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class QueryRequest(BaseModel):
    question: str
    top_k: int = 5

class QueryResponse(BaseModel):
    answer: str
    sources: list[dict]
    thinking: Optional[str] = None

class IngestRequest(BaseModel):
    video_id: str
    video_name: str
    chunk_size: int = 300

class IngestResponse(BaseModel):
    success: bool
    video_id: str
    video_name: str
    chunks_inserted: Optional[int] = None
    total_chunks_in_db: Optional[int] = None
    error: Optional[str] = None

def generate(question: str, chunks: list[dict]) -> str:
    """
    Generate answer using Hugging Face local LLM
    
    Args:
        question: User's question
        chunks: Retrieved context chunks
    
    Returns:
        Generated answer from local LLM
    """
    # Create a shorter context by limiting chunk length
    context_parts = []
    for i, c in enumerate(chunks[:3]):  # Limit to 3 chunks
        text = c['text'][:200]  # Limit each chunk to 200 chars
        context_parts.append(f"Source {i+1}: {text}")
    context = "\n\n".join(context_parts)
    
    prompt = f"""Answer the question based on the context.

Context:
{context}

Question: {question}
Answer:"""
    
    try:
        model, tokenizer = get_model()
        
        # Set pad token if not already set
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token
        
        # Ensure we don't exceed token limits
        token_count = len(tokenizer.encode(prompt))
        logger.info(f"[GENERATE] Prompt has {token_count} tokens")
        
        inputs = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=512, padding=True)
        outputs = model.generate(
            inputs["input_ids"],
            attention_mask=inputs["attention_mask"],
            pad_token_id=tokenizer.pad_token_id,
            eos_token_id=tokenizer.eos_token_id,
            max_new_tokens=100,
            do_sample=False,
            temperature=None,
        )
        full_text = tokenizer.decode(outputs[0], skip_special_tokens=True)
        answer = full_text[len(prompt):].strip()
        logger.info(f"[GENERATE] Successfully generated answer ({len(answer)} chars)")
        return answer if answer else "Unable to generate an answer."
    except Exception as e:
        logger.error(f"[GENERATE] Error generating answer: {e}", exc_info=True)
        return f"Error generating answer: {str(e)}"

@app.get("/health")
def health_check():
    """Health check endpoint"""
    return {"status": "ok", "message": "RAG Video System is running"}

@app.post("/query", response_model=QueryResponse)
def query(q: QueryRequest):
    """
    Main query endpoint that retrieves relevant chunks and generates answer
    
    Args:
        q: QueryRequest with question and optional top_k parameter
    
    Returns:
        QueryResponse with answer and source chunks
    """
    try:
        logger.info(f"[QUERY] Question received: {q.question}")
        logger.info(f"[QUERY] Generating embedding for question...")
        q_vec = embed(q.question)
        logger.info(f"[QUERY] Embedding generated, length: {len(q_vec)}")
        
        logger.info(f"[SEARCH] Starting vector search for top {q.top_k} chunks...")
        results = vector_search(q_vec, q.top_k)
        logger.info(f"[SEARCH] Found {len(results) if results else 0} chunks")
        
        if not results:
            logger.warning(f"[SEARCH] No results found for query")
            return QueryResponse(
                answer="No relevant information found in the knowledge base.",
                sources=[],
                thinking="No chunks were retrieved from the vector search."
            )
        
        logger.info(f"[GENERATE] Generating answer from {len(results)} chunks...")
        answer = generate(q.question, results)
        logger.info(f"[GENERATE] Answer generated successfully")
        
        return QueryResponse(
            answer=answer,
            sources=results,
            thinking=f"Retrieved {len(results)} chunks using vector similarity search"
        )
    except Exception as e:
        logger.error(f"[ERROR] Error processing query: {str(e)}", exc_info=True)
        return QueryResponse(
            answer=f"Error processing query: {str(e)}",
            sources=[],
            thinking=str(e)
        )

@app.post("/ingest", response_model=IngestResponse)
def ingest(req: IngestRequest):
    """
    Ingest a YouTube video by ID
    
    Args:
        req: IngestRequest with video_id, video_name, and optional chunk_size
    
    Returns:
        IngestResponse with ingestion status
    """
    logger.info(f"[INGEST] Ingestion request: {req.video_id}")
    # Pass None for video_name to auto-fetch from YouTube
    result = ingest_video(req.video_id, video_name=None, chunk_size=req.chunk_size, verbose=True)
    logger.info(f"[INGEST] Ingestion completed: {result}")
    
    return IngestResponse(
        success=result.get("success", False),
        video_id=result.get("video_id"),
        video_name=result.get("video_name"),
        chunks_inserted=result.get("chunks_inserted"),
        total_chunks_in_db=result.get("total_chunks_in_db"),
        error=result.get("error")
    )

@app.get("/debug/chunks")
def get_debug_chunks(limit: int = 5):
    """Debug endpoint to view stored chunks"""
    from .query import get_all_chunks
    chunks = get_all_chunks(limit)
    return {"count": len(chunks), "chunks": chunks}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
