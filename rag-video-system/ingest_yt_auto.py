#!/usr/bin/env python3
"""
CLI wrapper for YouTube video ingestion.
Uses the backend.ingest module for all ingestion logic.
"""

import sys
import os

# Add backend to path
sys.path.insert(0, os.path.dirname(__file__))

from backend.ingest import ingest_video

def main():
    """CLI entry point for video ingestion"""
    if len(sys.argv) < 2:
        print("Usage: python ingest_yt_auto.py VIDEO_ID [VIDEO_NAME]")
        print("\nExample:")
        print("  python ingest_yt_auto.py Ilg3gGewQ5U 'My Video'")
        sys.exit(1)
    
    video_id = sys.argv[1]
    video_name = sys.argv[2] if len(sys.argv) > 2 else video_id
    
    print("=" * 70)
    print("YouTube Caption Ingestion Tool (Auto-Generated Captions Supported)")
    print("=" * 70)
    
    result = ingest_video(video_id, video_name, verbose=True)
    
    if result["success"]:
        print(f"\n✓ Video ingested successfully!")
        print(f"  Chunks inserted: {result['chunks_inserted']}")
        print(f"  Total chunks in database: {result['total_chunks_in_db']}")
        print("\n  Refresh http://localhost:5173 to use it in queries")
    else:
        print(f"\n✗ Ingestion failed: {result['error']}")
        sys.exit(1)
    
    print("=" * 70)

if __name__ == "__main__":
    main()
