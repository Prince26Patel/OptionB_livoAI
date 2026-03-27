"""YouTube video ingestion module using yt-dlp for auto-generated captions"""

import sys
import subprocess
import shutil
import json
import logging
from pathlib import Path
from .embeddings import embed
from .config import SUPABASE_URL, SUPABASE_KEY
from supabase import create_client

# Setup logging
logger = logging.getLogger(__name__)

# Initialize Supabase client
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


def get_video_info(video_id: str) -> dict:
    """
    Get video title and metadata from YouTube using yt-dlp
    
    Args:
        video_id: YouTube video ID
    
    Returns:
        Dict with 'title' and other video info
    
    Raises:
        Exception: If video info cannot be retrieved
    """
    try:
        logger.info(f"[INGEST] Fetching video info for {video_id}...")
        cmd = [
            sys.executable, "-m", "yt_dlp",
            "--dump-json",
            "--skip-download",
            f"https://www.youtube.com/watch?v={video_id}"
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        
        if result.returncode != 0:
            logger.warning(f"[INGEST] Could not fetch video info: {result.stderr[:100]}")
            return {"title": f"YouTube Video {video_id}"}
        
        data = json.loads(result.stdout)
        title = data.get("title", f"YouTube Video {video_id}")
        logger.info(f"[INGEST] Got video title: {title}")
        return {"title": title}
        
    except Exception as e:
        logger.warning(f"[INGEST] Error fetching video info: {str(e)[:100]}")
        return {"title": f"YouTube Video {video_id}"}


def download_captions(video_id: str, verbose: bool = True) -> str:
    """
    Download captions from YouTube using yt-dlp (supports auto-generated captions)
    
    Args:
        video_id: YouTube video ID
        verbose: Print status messages
    
    Returns:
        Path to downloaded VTT caption file
    
    Raises:
        Exception: If download fails
    """
    if verbose:
        print(f"Downloading captions from video {video_id}...", end=" ", flush=True)
    
    temp_dir = Path("temp_captions")
    temp_dir.mkdir(exist_ok=True)
    
    try:
        # Use yt-dlp to download captions (auto-generated or not)
        cmd = [
            sys.executable, "-m", "yt_dlp",
            "--write-auto-subs",  # Download auto-generated captions
            "--sub-lang", "en",
            "--skip-download",
            "-o", str(temp_dir / "%(title)s.%(ext)s"),
            f"https://www.youtube.com/watch?v={video_id}"
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        
        if result.returncode != 0:
            raise Exception(f"yt-dlp error: {result.stderr}")
        
        # Find the downloaded caption file
        caption_files = list(temp_dir.glob("*.en.vtt"))
        
        if not caption_files:
            raise Exception("No caption file found")
        
        caption_file = caption_files[0]
        if verbose:
            print(f"✓ Downloaded")
        
        return str(caption_file)
        
    except Exception as e:
        if verbose:
            print(f"✗ {str(e)[:60]}")
        raise


def parse_vtt(vtt_file: str) -> list[dict]:
    """
    Parse VTT caption file into transcript format
    
    Args:
        vtt_file: Path to VTT file
    
    Returns:
        List of transcript entries with 'start', 'duration', and 'text' keys
    """
    entries = []
    
    with open(vtt_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        
        if '-->' in line:
            try:
                start_str = line.split('-->')[0].strip()
                parts = start_str.split(':')
                time = int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
                
                # Get text from next line(s)
                text = ""
                i += 1
                while i < len(lines) and lines[i].strip() and '-->' not in lines[i]:
                    text += " " + lines[i].strip()
                    i += 1
                
                if text.strip():
                    entries.append({
                        "start": time,
                        "duration": 1,
                        "text": text.strip()
                    })
            except:
                pass
        i += 1
    
    return entries


def chunk_transcript(transcript: list[dict], video_name: str, chunk_size: int = 300) -> list[dict]:
    """
    Convert transcript entries into fixed-size chunks
    
    Args:
        transcript: List of transcript entries
        video_name: Name of the video source
        chunk_size: Target number of words per chunk
    
    Returns:
        List of chunks with 'source', 'start_time', and 'text' keys
    """
    chunks = []
    current_text = ""
    current_start = 0
    
    for entry in transcript:
        if not current_text:
            current_start = entry["start"]
        current_text += " " + entry["text"]
        word_count = len(current_text.split())
        
        if word_count >= chunk_size:
            chunks.append({
                "source": video_name,
                "start_time": current_start,
                "text": current_text.strip()
            })
            current_text = ""
    
    # Add remaining text
    if current_text.strip():
        chunks.append({
            "source": video_name,
            "start_time": current_start,
            "text": current_text.strip()
        })
    
    return chunks


def ingest_video(video_id: str, video_name: str = None, chunk_size: int = 300, verbose: bool = True) -> dict:
    """
    Download, parse, and ingest video captions into the database
    
    Args:
        video_id: YouTube video ID
        video_name: Human-readable name for the video (auto-fetched if not provided)
        chunk_size: Target number of words per chunk
        verbose: Print status messages
    
    Returns:
        Dict with 'success', 'chunks_inserted', 'total_chunks_in_db', and 'error' (if failed)
    """
    caption_file = None
    try:
        # Get video title if not provided
        if not video_name or video_name == 'Auto-extracted Video':
            if verbose:
                print("Fetching video title...", end=" ", flush=True)
            video_info = get_video_info(video_id)
            video_name = video_info.get("title", f"YouTube Video {video_id}")
            if verbose:
                print(f"✓ Got: {video_name[:50]}")
        
        # Download captions
        caption_file = download_captions(video_id, verbose)
        
        # Parse VTT file
        if verbose:
            print("Parsing captions...", end=" ", flush=True)
        transcript = parse_vtt(caption_file)
        if verbose:
            print(f"✓ Got {len(transcript)} entries")
        
        if not transcript:
            raise Exception("No text extracted from captions")
        
        # Chunk the transcript
        if verbose:
            print("Chunking content...", end=" ", flush=True)
        chunks = chunk_transcript(transcript, video_name, chunk_size)
        if verbose:
            print(f"✓ Created {len(chunks)} chunks")
        
        # Generate embeddings and insert
        if verbose:
            print("Generating embeddings and storing...")
        
        for i, chunk in enumerate(chunks):
            if verbose:
                print(f"  [{i+1:3d}/{len(chunks)}]", end="\r", flush=True)
            
            embedding = embed(chunk["text"])
            supabase.table("video_chunks").insert({
                "source": chunk["source"],
                "start_time": chunk["start_time"],
                "text": chunk["text"],
                "embedding": embedding,
            }).execute()
        
        if verbose:
            print(f"  ✓ Inserted all chunks        \n")
        
        # Get total count
        result = supabase.table("video_chunks").select("count", count="exact").execute()
        total_count = result.count if hasattr(result, 'count') else 0
        
        return {
            "success": True,
            "chunks_inserted": len(chunks),
            "total_chunks_in_db": total_count,
            "video_name": video_name,
            "video_id": video_id
        }
        
    except Exception as e:
        if verbose:
            print(f"\n✗ Error: {type(e).__name__}: {str(e)}")
        return {
            "success": False,
            "error": f"{type(e).__name__}: {str(e)}",
            "video_id": video_id,
            "video_name": video_name
        }
    
    finally:
        # Cleanup temp files
        if Path("temp_captions").exists():
            shutil.rmtree("temp_captions")
