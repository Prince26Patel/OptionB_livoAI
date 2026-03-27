#!/usr/bin/env python3
import requests
import json
import sys
from typing import Dict, List

API_URL = "http://localhost:8000/query"
EVAL_FILE = "eval_set.json"

def run_eval() -> Dict:
    """Run evaluation against all QA pairs"""
    
    try:
        with open(EVAL_FILE, "r") as f:
            evals = json.load(f)
    except FileNotFoundError:
        print(f"Error: {EVAL_FILE} not found")
        sys.exit(1)
    
    results = {
        "total": len(evals),
        "source_hits": 0,
        "time_hits": 0,
        "both_hits": 0,
        "details": []
    }
    
    print("=" * 80)
    print("RAG EVALUATION RESULTS")
    print("=" * 80)
    print()
    
    for eval_item in evals:
        eval_id = eval_item["id"]
        question = eval_item["question"]
        expected_source = eval_item["expected_source"]
        expected_timerange = eval_item["expected_timerange"]
        
        print(f"[{eval_id}] {question}")
        
        try:
            # Query the API
            response = requests.post(
                API_URL,
                json={"question": question, "top_k": 3},
                timeout=30
            )
            response.raise_for_status()
            data = response.json()
            
            sources = data.get("sources", [])
            
            if not sources:
                print("  ✗ No sources retrieved")
                results["details"].append({
                    "id": eval_id,
                    "question": question,
                    "source_hit": False,
                    "time_hit": False,
                    "reason": "No sources retrieved"
                })
                print()
                continue
            
            top_source = sources[0].get("source")
            top_time = sources[0].get("start_time", 0)
            top_text = sources[0].get("text", "")[:100] + "..."
            
            # Check hits
            source_hit = top_source == expected_source
            time_hit = expected_timerange[0] <= top_time <= expected_timerange[1]
            both_hit = source_hit and time_hit
            
            # Update counters
            if source_hit:
                results["source_hits"] += 1
            if time_hit:
                results["time_hits"] += 1
            if both_hit:
                results["both_hits"] += 1
            
            # Print results
            source_status = "✓" if source_hit else "✗"
            time_status = "✓" if time_hit else "✗"
            
            print(f"  Source: {source_status} (got {top_source}, expected {expected_source})")
            print(f"  Time:   {time_status} (got {top_time}s, expected {expected_timerange[0]}-{expected_timerange[1]}s)")
            print(f"  Text:   {top_text}")
            
            results["details"].append({
                "id": eval_id,
                "question": question,
                "retrieved_source": top_source,
                "retrieved_time": top_time,
                "expected_source": expected_source,
                "expected_timerange": expected_timerange,
                "source_hit": source_hit,
                "time_hit": time_hit
            })
            
        except requests.exceptions.RequestException as e:
            print(f"  ✗ Error: {e}")
            results["details"].append({
                "id": eval_id,
                "question": question,
                "error": str(e)
            })
        
        print()
    
    # Summary
    print("=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print(f"Total Questions:  {results['total']}")
    print(f"Source Hits:      {results['source_hits']}/{results['total']} ({100*results['source_hits']/results['total']:.1f}%)")
    print(f"Time Hits:        {results['time_hits']}/{results['total']} ({100*results['time_hits']/results['total']:.1f}%)")
    print(f"Both Hit:         {results['both_hits']}/{results['total']} ({100*results['both_hits']/results['total']:.1f}%)")
    print("=" * 80)
    
    return results

if __name__ == "__main__":
    print("Checking if API is available...")
    try:
        requests.get("http://localhost:8000/health", timeout=5)
    except requests.exceptions.RequestException:
        print("Error: FastAPI server is not running on http://localhost:8000")
        print("Start the server with: uvicorn backend.main:app --reload")
        sys.exit(1)
    
    results = run_eval()
    
    # Save results
    with open("eval_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to eval_results.json")
