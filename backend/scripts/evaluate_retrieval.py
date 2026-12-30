import json
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.config import MAX_DISTANCE
from app.services import retrieval


DATASET_PATH = Path(__file__).resolve().parent / "retrieval_eval_dataset.json"
RESULTS_PATH = BACKEND_DIR / "retrieval_eval_results.json"
THRESHOLDS = [0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80]


def raw_retrieve_without_threshold(query: str, n_results: int = 3) -> list[dict]:
    """
    Run the real query expansion, ChromaDB lookup, and chunk integrity
    verification, returning verified candidates with raw cosine distances.
    """
    collection = retrieval.get_collection()
    total_chunks = collection.count()
    if total_chunks == 0:
        return []

    retrieved: dict[tuple[str, int, str], dict] = {}
    for search_query in retrieval.expand_query(query):
        results = collection.query(
            query_texts=[search_query],
            n_results=min(n_results, total_chunks),
            include=["documents", "metadatas", "distances"],
        )

        for document, metadata, distance in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            if not retrieval.verify_retrieved_chunk(document, metadata):
                continue
            key = (metadata["source"], metadata["chunk_index"], document)
            if key not in retrieved or distance < retrieved[key]["distance"]:
                retrieved[key] = {
                    "source": metadata["source"],
                    "chunk_index": metadata["chunk_index"],
                    "distance": float(distance),
                }

    return sorted(retrieved.values(), key=lambda item: item["distance"])[:n_results]


def score_threshold(cases: list[dict], threshold: float) -> dict:
    in_scope_total = 0
    in_scope_hit_at_1 = 0
    in_scope_hit_at_3 = 0
    mrr_sum = 0.0
    true_positives = 0
    false_negatives = 0

    oos_total = 0
    true_negatives = 0
    false_positives = 0

    for case in cases:
        accepted = [
            item for item in case["candidates"] if item["distance"] <= threshold
        ]
        if case["in_scope"]:
            in_scope_total += 1
            if accepted:
                true_positives += 1
                sources = [item["source"] for item in accepted]
                if sources[0] == case["expected_source"]:
                    in_scope_hit_at_1 += 1
                if case["expected_source"] in sources:
                    in_scope_hit_at_3 += 1
                    rank = sources.index(case["expected_source"]) + 1
                    mrr_sum += 1.0 / rank
            else:
                false_negatives += 1
        else:
            oos_total += 1
            if not accepted:
                true_negatives += 1
            else:
                false_positives += 1

    precision = (
        true_positives / (true_positives + false_positives)
        if (true_positives + false_positives)
        else 0.0
    )
    recall = true_positives / in_scope_total if in_scope_total else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if (precision + recall)
        else 0.0
    )

    return {
        "threshold": threshold,
        "in_scope_hit_at_1": round(in_scope_hit_at_1 / in_scope_total, 4),
        "in_scope_hit_at_3": round(in_scope_hit_at_3 / in_scope_total, 4),
        "mrr": round(mrr_sum / in_scope_total, 4),
        "oos_rejection_rate": round(true_negatives / oos_total, 4),
        "false_accepts": false_positives,
        "false_rejects": false_negatives,
        "f1": round(f1, 4),
    }


def main():
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    print("=" * 78)
    print(f"RETRIEVAL EVALUATION BENCHMARK ({len(dataset)} queries)")
    print(f"Configured MAX_DISTANCE: {MAX_DISTANCE}")
    print("=" * 78)

    cases = []
    latencies_ms = []

    for item in dataset:
        start = time.perf_counter()
        candidates = raw_retrieve_without_threshold(item["query"], n_results=3)
        elapsed_ms = (time.perf_counter() - start) * 1000
        latencies_ms.append(elapsed_ms)

        cases.append({
            **item,
            "candidates": candidates,
            "best_source": candidates[0]["source"] if candidates else None,
            "best_distance": round(candidates[0]["distance"], 4) if candidates else None,
            "latency_ms": round(elapsed_ms, 2),
        })

    print("\nPER-QUERY RESULTS (raw best verified match):")
    for case in cases:
        label = f"EXPECT {case['expected_source']}" if case["in_scope"] else "EXPECT OOS"
        best_dist = f"{case['best_distance']:.4f}" if case["best_distance"] is not None else "NONE"
        print(
            f"  {case['id']:10s} | {label:28s} | best={str(case['best_source']):22s} "
            f"| dist={best_dist} | {case['latency_ms']:5.1f}ms"
        )

    sweep = [score_threshold(cases, threshold) for threshold in THRESHOLDS]
    print("\nTHRESHOLD SWEEP:")
    print("  Thresh | Hit@1  | Hit@3  | MRR    | OOS Rej | FA | FR | F1")
    print("  " + "-" * 62)
    for row in sweep:
        marker = " <-- current" if row["threshold"] == MAX_DISTANCE else ""
        print(
            f"  {row['threshold']:6.2f} | {row['in_scope_hit_at_1']:6.3f} | "
            f"{row['in_scope_hit_at_3']:6.3f} | {row['mrr']:6.3f} | "
            f"{row['oos_rejection_rate']:7.3f} | {row['false_accepts']:2d} | "
            f"{row['false_rejects']:2d} | {row['f1']:.3f}{marker}"
        )

    current_metrics = next(
        (row for row in sweep if row["threshold"] == MAX_DISTANCE),
        score_threshold(cases, MAX_DISTANCE),
    )

    avg_latency_ms = round(sum(latencies_ms) / len(latencies_ms), 2)
    report = {
        "configured_max_distance": MAX_DISTANCE,
        "query_count": len(cases),
        "avg_retrieval_latency_ms": avg_latency_ms,
        "current_threshold_metrics": current_metrics,
        "threshold_sweep": sweep,
        "cases": cases,
    }
    RESULTS_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print("\n" + "=" * 78)
    print(f"Average retrieval latency: {avg_latency_ms:.2f} ms")
    print(f"Saved detailed report to: {RESULTS_PATH}")
    print("=" * 78)


if __name__ == "__main__":
    main()
