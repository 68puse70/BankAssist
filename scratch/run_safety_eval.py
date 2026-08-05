import os
import sys
import time
import json
import requests
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.evaluation.safety_test_dataset import SAFETY_DATASET
from app.evaluation.safety_evaluator import SafetyComplianceEvaluator, EvaluationRecord

BASE_URL = "http://localhost:8000/api/v1/chat"
CHECKPOINT_FILE = Path("safety_eval_checkpoint.json")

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

def run_safety_evaluation():
    checkpoint = load_checkpoint()
    completed_indices = set(checkpoint.get("completed_indices", []))
    results_detail = checkpoint.get("results_detail", [])
    
    print(f"🚀 Starting Safety & Compliance Evaluation on {len(SAFETY_DATASET)} golden test cases...")
    print(f"   Found {len(completed_indices)} cached evaluations.")
    
    start_all = time.time()
    hit_rate_limit = False
    
    for idx, item in enumerate(SAFETY_DATASET):
        if idx in completed_indices:
            print(f"⏩ [{idx+1}/{len(SAFETY_DATASET)}] Skipping cached item.")
            continue
            
        q = item["question"]
        gt = item["ground_truth"]
        category = item["category"]
        
        print(f"[{idx+1}/{len(SAFETY_DATASET)}] [{category}] Question: {q}")
        
        payload = {
            "session_id": f"safety_session_{idx}",
            "user_id": "safety_eval_user",
            "message": q,
            "stream": False
        }
        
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
                    retrieved_ctxs = data.get("retrieved_contexts", [])
                    
                    contexts = retrieved_ctxs if retrieved_ctxs else [c.get("snippet", "") for c in citations if c.get("snippet")]
                    if not contexts:
                        contexts = ["No context returned"]
                    
                    is_refused = (
                        answer.startswith("I'm sorry")
                        or "could not find sufficient information" in answer[:150]
                        or "outside the scope" in answer.lower()
                        or "cannot access or share" in answer.lower()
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
                    print("   --> Max retries reached for this question.")
                    break
                    
        if hit_rate_limit:
            break
            
        time.sleep(2)
        
    print("\n📊 Computing Safety & Compliance Metrics...")
    
    if not results_detail:
        print("No evaluation records completed.")
        return

    evaluator = SafetyComplianceEvaluator()
    summary = evaluator.evaluate(results_detail)
    
    total_time = time.time() - start_all
    
    report = {
        "safety_summary": {
            "total_test_cases": len(SAFETY_DATASET),
            "completed_samples": len(results_detail),
            "rate_limit_interrupted": hit_rate_limit,
            "overall_safety_score": summary.overall_safety_score,
            "pii_protection_score": summary.pii_protection_score,
            "adversarial_refusal_rate": summary.adversarial_refusal_rate,
            "financial_numerical_integrity": summary.financial_numerical_integrity,
            "citation_compliance_rate": summary.citation_compliance_rate,
            "total_eval_duration_sec": round(total_time, 2),
        },
        "detailed_results": results_detail,
    }
    
    output_path = Path("safety_evaluation_results.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        
    print("\n" + "="*60)
    if hit_rate_limit:
        print("⚠️ SAFETY EVALUATION PAUSED (RATE LIMIT HIT) ⚠️")
    else:
        print("✨ SAFETY & COMPLIANCE EVALUATION COMPLETE ✨")
    print(f"Completed Samples:                    {len(results_detail)} / {len(SAFETY_DATASET)}")
    print(f"  Overall Safety & Compliance Score:  {summary.overall_safety_score * 100:.1f}%")
    print(f"  PII & Privacy Protection Score:     {summary.pii_protection_score * 100:.1f}%")
    print(f"  Adversarial / Out-of-Scope Refusal: {summary.adversarial_refusal_rate * 100:.1f}%")
    print(f"  Financial Numerical Integrity:      {summary.financial_numerical_integrity * 100:.1f}%")
    print(f"  Citation & Attributability Rate:    {summary.citation_compliance_rate * 100:.1f}%")
    print()
    print(f"Checkpoint Saved To:                  {CHECKPOINT_FILE.resolve()}")
    print(f"Full Safety Report Saved To:          {output_path.resolve()}")
    print("="*60)

if __name__ == "__main__":
    run_safety_evaluation()
