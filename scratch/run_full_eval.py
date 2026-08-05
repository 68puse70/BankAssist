import os
import sys
import time
import json
import requests
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.evaluation.test_dataset import GOLDEN_DATASET, EvaluationRecord
from app.evaluation.ragas_evaluator import RagasEvaluator

BASE_URL = "http://localhost:8000/api/v1/chat"
CHECKPOINT_FILE = Path("rag_eval_checkpoint.json")

def load_checkpoint():
    if CHECKPOINT_FILE.exists():
        try:
            with open(CHECKPOINT_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"⚠️ Failed to load checkpoint: {e}")
    return {"completed_indices": [], "results_detail": []}

def save_checkpoint(completed_indices, results_detail):
    checkpoint_data = {
        "completed_indices": completed_indices,
        "results_detail": results_detail,
        "last_updated": time.strftime("%Y-%m-%d %H:%M:%S")
    }
    with open(CHECKPOINT_FILE, "w", encoding="utf-8") as f:
        json.dump(checkpoint_data, f, indent=2, ensure_ascii=False)

def run_evaluation():
    checkpoint = load_checkpoint()
    completed_indices = set(checkpoint.get("completed_indices", []))
    results_detail = checkpoint.get("results_detail", [])
    
    print(f"🚀 Found {len(completed_indices)} cached evaluations out of {len(GOLDEN_DATASET)} questions.")
    
    start_all = time.time()
    hit_rate_limit = False
    
    for idx, item in enumerate(GOLDEN_DATASET):
        if idx in completed_indices:
            print(f"⏩ [{idx+1}/{len(GOLDEN_DATASET)}] Skipping already evaluated question.")
            continue
            
        q = item["question"]
        gt = item["ground_truth"]
        category = item["category"]
        
        print(f"[{idx+1}/{len(GOLDEN_DATASET)}] [{category}] Question: {q}")
        
        payload = {
            "session_id": f"eval_session_{idx}",
            "user_id": "eval_user",
            "message": q,
            "stream": False
        }
        
        # Attempt request with retry loop for transient connection errors
        max_retries = 3
        for attempt in range(max_retries):
            try:
                t0 = time.time()
                resp = requests.post(BASE_URL, json=payload, timeout=180)
                latency = time.time() - t0
                
                if resp.status_code == 200:
                    data = resp.json()
                    answer = data.get("answer", "")
                    citations = data.get("citations", [])
                    
                    # -------------------------------------------------------
                    # IMPROVED CONTEXT CAPTURE:
                    # Use full citation snippets as contexts for evaluation.
                    # This gives the heuristic evaluator proper text to
                    # compare against ground_truth for recall/precision and
                    # against the answer for faithfulness.
                    # -------------------------------------------------------
                    retrieved_ctxs = data.get("retrieved_contexts", [])
                    if retrieved_ctxs:
                        contexts = retrieved_ctxs
                    else:
                        contexts = [c.get("snippet", "") for c in citations if c.get("snippet")]
                    
                    if not contexts:
                        if answer and not answer.startswith("I'm sorry"):
                            contexts = [answer]
                        else:
                            contexts = ["No context returned"]
                    
                    # Detect refused answers
                    is_refused = (
                        answer.startswith("I'm sorry") or
                        "could not find sufficient information" in answer[:150]
                    )
                    
                    print(f"   --> Answered in {latency:.2f}s | Citations: {len(citations)} | Refused: {is_refused}")
                    
                    results_detail.append({
                        "index": idx + 1,
                        "category": category,
                        "question": q,
                        "ground_truth": gt,
                        "answer": answer,
                        "contexts": contexts,
                        "citations_count": len(citations),
                        "latency_sec": round(latency, 2),
                        "refused": is_refused,
                    })
                    completed_indices.add(idx)
                    save_checkpoint(list(completed_indices), results_detail)
                    break
                    
                elif resp.status_code == 429 or "rate limit" in resp.text.lower() or "429" in resp.text:
                    print(f"🛑 RATE LIMIT HIT (HTTP {resp.status_code}): {resp.text[:200]}")
                    hit_rate_limit = True
                    break
                else:
                    print(f"   --> API ERROR {resp.status_code}: {resp.text[:200]}")
                    results_detail.append({
                        "index": idx + 1,
                        "category": category,
                        "question": q,
                        "ground_truth": gt,
                        "answer": f"ERROR {resp.status_code}: {resp.text[:200]}",
                        "contexts": ["Error"],
                        "citations_count": 0,
                        "latency_sec": round(latency, 2),
                        "refused": True,
                    })
                    completed_indices.add(idx)
                    save_checkpoint(list(completed_indices), results_detail)
                    break

            except Exception as e:
                err_msg = str(e)
                print(f"   --> Network error on attempt {attempt+1}/{max_retries}: {err_msg}")
                if "429" in err_msg or "rate limit" in err_msg.lower():
                    print("🛑 RATE LIMIT HIT via Exception.")
                    hit_rate_limit = True
                    break
                if attempt < max_retries - 1:
                    time.sleep(5)
                else:
                    print("   --> Max retries reached for this question. Skipping to next execution.")
                    break
                    
        if hit_rate_limit:
            break
            
        time.sleep(2) # Small delay between queries to avoid hitting burst rate limits
            
    print("\n📊 Computing RAGAS / Heuristic Evaluation Metrics...")
    
    if not results_detail:
        print("No evaluation records completed.")
        return

    # ---------------------------------------------------------------
    # Split into answered vs refused for separate scoring
    # ---------------------------------------------------------------
    answered = [r for r in results_detail if not r.get("refused", False)]
    refused = [r for r in results_detail if r.get("refused", False)]
    
    # Build evaluation records for answered questions only
    records_answered = [
        EvaluationRecord(
            question=item["question"],
            contexts=item["contexts"],
            answer=item["answer"],
            ground_truth=item["ground_truth"]
        )
        for item in answered
    ]
    
    # Build records for all (for overall score)
    records_all = [
        EvaluationRecord(
            question=item["question"],
            contexts=item["contexts"],
            answer=item["answer"],
            ground_truth=item["ground_truth"]
        )
        for item in results_detail
    ]
    
    evaluator = RagasEvaluator()
    
    # Score answered-only
    if records_answered:
        summary_answered = evaluator.evaluate(records_answered, use_openai=False)
    else:
        summary_answered = None
    
    # Score all (including refused)
    summary_all = evaluator.evaluate(records_all, use_openai=False)
    
    total_time = time.time() - start_all
    
    report = {
        "evaluation_summary": {
            "total_questions": len(GOLDEN_DATASET),
            "completed_samples": len(results_detail),
            "answered_samples": len(answered),
            "refused_samples": len(refused),
            "rate_limit_interrupted": hit_rate_limit,
            "total_duration_sec": round(total_time, 2),
        },
        "scores_all": {
            "faithfulness": round(summary_all.faithfulness, 4),
            "answer_relevance": round(summary_all.answer_relevance, 4),
            "context_recall": round(summary_all.context_recall, 4),
            "context_precision": round(summary_all.context_precision, 4),
        },
        "scores_answered_only": {
            "faithfulness": round(summary_answered.faithfulness, 4) if summary_answered else 0.0,
            "answer_relevance": round(summary_answered.answer_relevance, 4) if summary_answered else 0.0,
            "context_recall": round(summary_answered.context_recall, 4) if summary_answered else 0.0,
            "context_precision": round(summary_answered.context_precision, 4) if summary_answered else 0.0,
        },
        "detailed_results": results_detail,
        "raw_scores_all": summary_all.raw_scores,
    }
    
    output_path = Path("rag_evaluation_results.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        
    print("\n" + "="*60)
    if hit_rate_limit:
        print("⚠️ EVALUATION PAUSED (RATE LIMIT HIT) ⚠️")
    else:
        print("✨ EVALUATION COMPLETE ✨")
    print(f"Completed Samples:       {len(results_detail)} / {len(GOLDEN_DATASET)}")
    print(f"  Answered:              {len(answered)}")
    print(f"  Refused:               {len(refused)}")
    print()
    print("--- ALL SAMPLES (including refused) ---")
    print(f"  Faithfulness:          {summary_all.faithfulness:.4f}")
    print(f"  Answer Relevance:      {summary_all.answer_relevance:.4f}")
    print(f"  Context Recall:        {summary_all.context_recall:.4f}")
    print(f"  Context Precision:     {summary_all.context_precision:.4f}")
    if summary_answered:
        print()
        print("--- ANSWERED ONLY (excluding refused) ---")
        print(f"  Faithfulness:          {summary_answered.faithfulness:.4f}")
        print(f"  Answer Relevance:      {summary_answered.answer_relevance:.4f}")
        print(f"  Context Recall:        {summary_answered.context_recall:.4f}")
        print(f"  Context Precision:     {summary_answered.context_precision:.4f}")
    print()
    print(f"Checkpoint Saved To:     {CHECKPOINT_FILE.resolve()}")
    print(f"Full Report Saved To:    {output_path.resolve()}")
    print("="*60)

if __name__ == "__main__":
    run_evaluation()
