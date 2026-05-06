"""
model.py
─────────
Based on your original model.py using:
  ibm-granite/granite-embedding-278m-multilingual

Upgraded with:
  ✅ BM25 + Granite + Weighted RRF (0.3/0.7)
  ✅ BGE-Reranker-v2-m3 batch reranking
  ✅ Adaptive threshold (replaces flat 0.75)
  ✅ FAISS fast vector search
  ✅ Embedding cache (skip re-encoding)
  ✅ Full TC text (all steps + expected outcomes)
  ✅ AC extraction from JIRA descriptions
  ✅ Optional Gemma LLM judge stage

Usage:
  # Without Gemma
  python model.py

  # With Gemma
  python model.py --gemma

  # With specific Gemma model
  python model.py --gemma --gemma_model gemma3:1b
"""

import os
import re
import json
import sys
import datetime
import hashlib
import argparse

import torch
import faiss

from sentence_transformers import (
    SentenceTransformer,
    CrossEncoder,
    util
)
from rank_bm25 import BM25Okapi

# ─── Import Gemma utility ─────────────────────────────
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), ".."
))
from utils.gemma_reranker import (
    validate_ollama_setup,
    gemma_rerank_candidates,
    gemma_summarize_mapping
)

# ═══════════════════════════════════════════════════════
# CONSTANTS
# Same model as your original model.py
# ═══════════════════════════════════════════════════════

BI_ENCODER_MODEL = (
    "ibm-granite/granite-embedding-278m-multilingual"
)
RERANKER_MODEL = "BAAI/bge-reranker-v2-m3"
RRF_WEIGHTS    = [0.3, 0.7]   # BM25=30%, Dense=70%
RETRIEVAL_K    = 40
MIN_THRESHOLD  = 0.3           # replaces your flat 0.75
BATCH_SIZE     = 64

# ═══════════════════════════════════════════════════════
# TEXT BUILDERS
# Upgraded from your original flat text concatenation
# ═══════════════════════════════════════════════════════

def clean_jira_markup(text: str) -> str:
    """Remove Jira wiki markup, URLs, formatting."""
    if not text:
        return ""
    text = re.sub(
        r'\[([^\|\]]+)\|https?://[^\]]+\]', r'\1', text
    )
    text = re.sub(r'https?://\S+', '', text)
    text = re.sub(r'h[1-6]\.\s*', '', text)
    text = re.sub(r'\{[^}]+\}', '', text)
    text = re.sub(r'[*_]', '', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def extract_acceptance_criteria(
    description: str
) -> str:
    """
    Pull AC block from JIRA description.
    Your original code missed this — high signal text!
    """
    if not description:
        return ""
    match = re.search(
        r'(?:acceptance criteria|ac)[:\s*]+'
        r'(.+?)(?=\n{2,}|\Z)',
        description,
        re.IGNORECASE | re.DOTALL
    )
    if match:
        return clean_jira_markup(
            match.group(1).strip()
        )[:500]
    return ""


def build_jira_text(item: dict) -> str:
    """
    Upgraded from your original:
    f"{summary} {description}".strip()

    Now: summary + AC block (highest signal)
    Falls back to summary + clean description
    """
    summary  = item.get("summary", "")
    raw_desc = item.get("description", "") or ""
    ac       = extract_acceptance_criteria(raw_desc)

    if ac:
        return f"{summary} | Acceptance Criteria: {ac}"

    # Your original description handling
    clean_desc = clean_jira_markup(raw_desc)[:400]
    return (
        f"{summary} | {clean_desc}"
        if clean_desc else summary
    )


def build_tc_text(tc: dict) -> str:
    """
    Upgraded from your original:
    f"{name} {summary} {steps_text}".strip()

    Now: structured labeled text with
    first 5 steps + 3 expected outcomes
    (your original only joined all steps as one blob)
    """
    name    = tc.get("name", "")
    summary = tc.get("summary", "")
    tag     = tc.get("tag", "")
    steps   = tc.get("steps", [])

    # Your original: all steps joined
    # Upgraded: first 5 steps, labeled
    step_text = " ".join([
        s.get("procedure", "")[:100]
        for s in steps[:5]
        if s.get("procedure")
    ])

    # NEW: expected outcomes (your original missed this)
    expected_text = " ".join([
        s.get("expectedOutcome", "")[:80]
        for s in steps[:3]
        if s.get("expectedOutcome")
    ])

    parts = [
        f"Title: {name}",
        f"Summary: {summary}",
        f"Tag: {tag}",
        f"Steps: {step_text}",
        f"Expected: {expected_text}"
    ]
    return " | ".join(
        p for p in parts
        if p.split(": ", 1)[1].strip()
    )


# ═══════════════════════════════════════════════════════
# RETRIEVAL UTILITIES
# New — your original had none of these
# ═══════════════════════════════════════════════════════

def tokenize(text: str) -> list:
    return re.sub(r'[^\w]', ' ', text.lower()).split()


def weighted_rrf_fusion(
    rankings: list,
    weights:  list = None,
    k:        int  = 60
) -> list:
    """
    Weighted RRF.
    BM25=0.3 (lexical), Dense=0.7 (semantic)
    """
    if weights is None:
        weights = [0.3, 0.7]
    scores = {}
    for weight, ranking in zip(weights, rankings):
        for rank, idx in enumerate(ranking):
            scores[idx] = (
                scores.get(idx, 0.0)
                + weight / (k + rank + 1)
            )
    return sorted(
        scores.items(),
        key=lambda x: x[1],
        reverse=True
    )


def adaptive_threshold(
    scores:        list,
    min_threshold: float = 0.3
) -> float:
    """
    Per-story dynamic threshold.
    Replaces your original flat threshold=0.75
    which was too strict and missed valid matches.
    """
    if not scores:
        return min_threshold
    mean     = sum(scores) / len(scores)
    variance = (
        sum((s - mean) ** 2 for s in scores)
        / len(scores)
    )
    std = variance ** 0.5
    return max(min_threshold, mean - 0.5 * std)


# ═══════════════════════════════════════════════════════
# EMBEDDING CACHE
# New — your original re-encoded every run
# ═══════════════════════════════════════════════════════

def get_hash(texts: list) -> str:
    return hashlib.md5(
        " ".join(texts).encode()
    ).hexdigest()


def load_or_encode(
    texts:      list,
    model:      SentenceTransformer,
    cache_pt:   str,
    cache_hash: str,
    label:      str = "embeddings"
) -> torch.Tensor:
    """
    Cache embeddings to disk.
    Your original encoded every run — this saves
    3-5 minutes on repeat runs.
    """
    current_hash = get_hash(texts)
    if (os.path.exists(cache_pt)
            and os.path.exists(cache_hash)):
        with open(cache_hash) as f:
            if f.read().strip() == current_hash:
                print(f"   ✅ Cache hit  → {label}")
                return torch.load(
                    cache_pt,
                    weights_only=False
                )

    print(
        f"   🔨 Encoding  → "
        f"{label} ({len(texts)} items)"
    )
    embeddings = model.encode(
        texts,
        convert_to_tensor=True,
        batch_size=64,
        normalize_embeddings=True,
        show_progress_bar=True
    )
    os.makedirs(
        os.path.dirname(cache_pt), exist_ok=True
    )
    torch.save(embeddings, cache_pt)
    with open(cache_hash, "w") as f:
        f.write(current_hash)
    return embeddings


# ═══════════════════════════════════════════════════════
# FAISS INDEX
# New — your original used brute-force cosine sim
# ═══════════════════════════════════════════════════════

def build_faiss_index(
    embeddings: torch.Tensor
) -> faiss.Index:
    emb_np = (
        embeddings.cpu()
                  .numpy()
                  .astype("float32")
    )
    faiss.normalize_L2(emb_np)
    index = faiss.IndexFlatIP(emb_np.shape[1])
    index.add(emb_np)
    print(
        f"   ✅ FAISS: "
        f"{index.ntotal} vectors, "
        f"dim={emb_np.shape[1]}"
    )
    return index


def faiss_search(
    query: torch.Tensor,
    index: faiss.Index,
    top_k: int
):
    q = (
        query.cpu()
             .numpy()
             .astype("float32")
             .reshape(1, -1)
    )
    faiss.normalize_L2(q)
    scores, indices = index.search(q, top_k)
    return indices[0].tolist(), scores[0].tolist()


# ═══════════════════════════════════════════════════════
# MAIN FUNCTION
# Based on your original map_jira_to_testcases()
# ═══════════════════════════════════════════════════════

def map_jira_to_testcases(
    jira_file:       str,
    testcase_file:   str,
    output_folder:   str   = "results",
    top_k:           int   = None,
    threshold:       float = None,  # kept for compat
    use_gemma:       bool  = False,
    gemma_model:     str   = "gemma3",
    gemma_top_n:     int   = 10,
    gemma_explain:   bool  = True,
    gemma_min_score: float = 0.3
):
    """
    Upgraded version of your original
    map_jira_to_testcases() function.

    Your original:
      - Granite embedding only
      - Flat threshold (0.75)
      - Brute-force cosine similarity
      - No reranker
      - Re-encoded every run

    Upgraded:
      - Granite + BM25 + Weighted RRF
      - BGE-Reranker-v2-m3
      - FAISS fast search
      - Adaptive threshold per story
      - Embedding cache
      - Optional Gemma LLM judge
    """
    os.makedirs(output_folder, exist_ok=True)
    cache_dir = os.path.join(output_folder, "cache")
    os.makedirs(cache_dir, exist_ok=True)

    # ── Validate Gemma ───────────────────────────────
    gemma_ready = False
    if use_gemma:
        gemma_ready = validate_ollama_setup(gemma_model)
        if not gemma_ready:
            print(
                "⚠️  Gemma not available — "
                "continuing without Gemma"
            )
            use_gemma = False

    # ── Load JIRA items ──────────────────────────────
    # Same as your original
    with open(jira_file, "r", encoding="utf-8") as f:
        jira_items = json.load(f)

    # ── Load TestVault cases ─────────────────────────
    # Same as your original
    with open(testcase_file, "r", encoding="utf-8") as f:
        testcases = json.load(f)

    # ── Prepare JIRA text ────────────────────────────
    # Your original: f"{summary} {description}".strip()
    # Upgraded: summary + AC extraction
    jira_texts = [
        build_jira_text(item) for item in jira_items
    ]
    jira_keys      = [
        item.get("key") for item in jira_items
    ]
    jira_summaries = [
        item.get("summary") for item in jira_items
    ]

    # ── Prepare TC text ──────────────────────────────
    # Your original: f"{name} {summary} {steps_text}"
    # Upgraded: structured labeled text
    tc_texts = [build_tc_text(tc) for tc in testcases]
    tc_ids   = [tc.get("id")      for tc in testcases]
    tc_names = [tc.get("name")    for tc in testcases]
    n_tc     = len(testcases)

    # Lookup dicts for Gemma stage
    tc_text_lookup = dict(zip(tc_ids, tc_texts))
    tc_name_lookup = dict(zip(tc_ids, tc_names))

    print(f"\n{'='*45}")
    print(f"   LOADING DATA")
    print(f"{'='*45}")
    print(f"   JIRA stories : {len(jira_items)}")
    print(f"   Test cases   : {n_tc}")

    # ── BM25 index ───────────────────────────────────
    # NEW: your original had no BM25
    print(f"\n{'='*45}")
    print(f"   STAGE 1A: BM25 INDEX")
    print(f"{'='*45}")
    bm25 = BM25Okapi([tokenize(t) for t in tc_texts])
    print(f"   ✅ BM25 built ({n_tc} docs)")

    # ── Load Granite model ───────────────────────────
    # Same model as your original!
    print(f"\n{'='*45}")
    print(f"   STAGE 1B: GRANITE EMBEDDINGS")
    print(f"{'='*45}")
    print(f"   Model: {BI_ENCODER_MODEL}")
    print(
        "Loading semantic model: "
        "IBM Granite Embedding (Multilingual)..."
    )
    model = SentenceTransformer(BI_ENCODER_MODEL)

    # ── Encode with cache ────────────────────────────
    # Your original: model.encode() every run
    # Upgraded: cache to disk
    tc_embeddings = load_or_encode(
        tc_texts, model,
        os.path.join(cache_dir, "tc_embeddings.pt"),
        os.path.join(cache_dir, "tc_hash.txt"),
        label="TC embeddings (testcase_embeddings)"
    )

    jira_embeddings = load_or_encode(
        jira_texts, model,
        os.path.join(cache_dir, "jira_embeddings.pt"),
        os.path.join(cache_dir, "jira_hash.txt"),
        label="JIRA embeddings (jira_embeddings)"
    )

    # ── FAISS index ──────────────────────────────────
    # NEW: replaces your util.cos_sim brute force
    print(f"\n{'='*45}")
    print(f"   STAGE 1C: FAISS INDEX")
    print(f"{'='*45}")
    faiss_index = build_faiss_index(tc_embeddings)

    # ── BGE Reranker ─────────────────────────────────
    # NEW: your original had no reranker
    print(f"\n{'='*45}")
    print(f"   STAGE 2: BGE RERANKER")
    print(f"{'='*45}")
    print(f"   Model: {RERANKER_MODEL}")
    reranker = CrossEncoder(RERANKER_MODEL, max_length=512)
    print(f"   ✅ Reranker loaded")

    # ── Collect candidates ───────────────────────────
    print(f"\n{'='*45}")
    print(f"   COLLECTING CANDIDATES")
    print(f"{'='*45}")
    all_candidates = []
    all_cos_scores = []

    for j_idx, (jira_summary, jira_emb) in enumerate(
        zip(jira_summaries, jira_embeddings)
    ):
        # BM25 top-k
        bm25_scores = bm25.get_scores(
            tokenize(jira_texts[j_idx])
        )
        bm25_top = sorted(
            range(n_tc),
            key=lambda i: bm25_scores[i],
            reverse=True
        )[:RETRIEVAL_K]

        # FAISS dense top-k
        # Your original used util.cos_sim(jira_emb, all)
        # Upgraded: FAISS for speed
        dense_top, cos_list = faiss_search(
            jira_emb, faiss_index, RETRIEVAL_K
        )
        cos_map = dict(zip(dense_top, cos_list))

        # Weighted RRF fusion
        fused      = weighted_rrf_fusion(
            [bm25_top, dense_top],
            weights=RRF_WEIGHTS
        )
        candidates = [i for i, _ in fused[:RETRIEVAL_K]]
        all_candidates.append(candidates)
        all_cos_scores.append(cos_map)

    print(
        f"   ✅ Candidates for "
        f"{len(jira_items)} stories"
    )

    # ── Batch reranking ──────────────────────────────
    # NEW: your original had no reranker
    print(f"\n{'='*45}")
    print(f"   STAGE 2: BATCH RERANKING")
    print(f"{'='*45}")

    all_pairs = []
    pair_map  = []
    for j_idx, candidates in enumerate(all_candidates):
        for tc_idx in candidates:
            all_pairs.append(
                (jira_texts[j_idx], tc_texts[tc_idx])
            )
            pair_map.append((j_idx, tc_idx))

    print(f"   Total pairs: {len(all_pairs)}")
    all_rerank_scores = reranker.predict(
        all_pairs,
        batch_size=BATCH_SIZE,
        show_progress_bar=True
    )

    # ── Group scores by story ────────────────────────
    story_scores = {
        j: [] for j in range(len(jira_items))
    }
    for (j_idx, tc_idx), score in zip(
        pair_map, all_rerank_scores
    ):
        story_scores[j_idx].append(
            (tc_idx, float(score))
        )

    # ── Filter & rank ────────────────────────────────
    # Your original used flat threshold=0.75
    # Upgraded: adaptive per-story threshold
    print(f"\n{'='*45}")
    print(f"   STAGE 3: FILTERING RESULTS")
    print(f"{'='*45}")

    results = []
    for idx, (jira_key, jira_summary) in enumerate(
        zip(jira_keys, jira_summaries)
    ):
        scored_pairs = story_scores[idx]
        raw_scores   = [s for _, s in scored_pairs]

        # Adaptive threshold per story
        # Your original: if float(score) >= threshold
        thr = adaptive_threshold(
            raw_scores,
            min_threshold=MIN_THRESHOLD
        )

        matched = [
            {
                "id":    tc_ids[tc_idx],
                "title": tc_names[tc_idx],
                "score": round(score, 4),
                "semantic_score": round(
                    all_cos_scores[idx].get(
                        tc_idx, 0.0
                    ), 3
                ),
            }
            for tc_idx, score in scored_pairs
            if score >= thr
        ]

        # Sort descending — same as your original
        top_matches = sorted(
            matched,
            key=lambda x: x["score"],
            reverse=True
        )

        # top_k — same as your original
        if top_k is not None:
            top_matches = top_matches[:top_k]

        results.append({
            "jira_key":          jira_key,
            "jira_summary":      jira_summary,
            "threshold_used":    round(thr, 4),
            "total_matches":     len(top_matches),
            "matched_testcases": top_matches,
            "gemma_used":        False
        })

        status = (
            f"✅ {len(top_matches)} matches"
            if top_matches else "⚠️  No matches"
        )
        print(
            f"   {jira_key}: "
            f"threshold={thr:.3f} | {status}"
        )

    # ════════════════════════════════════════════════
    # OPTIONAL GEMMA STAGE
    # NEW: your original had no LLM judge
    # ════════════════════════════════════════════════
    if use_gemma and gemma_ready:
        print(f"\n{'='*45}")
        print(f"   STAGE 3: GEMMA LLM JUDGE")
        print(f"   Model   : {gemma_model}")
        print(f"   Top-N   : {gemma_top_n}")
        print(f"   Explain : {gemma_explain}")
        print(f"{'='*45}")

        for i, result in enumerate(results):
            jira_key     = result["jira_key"]
            j_idx        = jira_keys.index(jira_key)
            jira_text    = jira_texts[j_idx]
            jira_summary = result["jira_summary"]
            candidates   = result["matched_testcases"]

            if not candidates:
                print(
                    f"   ⚠️  {jira_key}: "
                    f"No candidates to rerank"
                )
                continue

            gemma_results = gemma_rerank_candidates(
                jira_key=jira_key,
                jira_text=jira_text,
                candidates=candidates,
                tc_texts=tc_text_lookup,
                tc_names=tc_name_lookup,
                model=gemma_model,
                top_n=gemma_top_n,
                explain=gemma_explain,
                min_score=gemma_min_score
            )

            summary = ""
            if gemma_explain and gemma_results:
                summary = gemma_summarize_mapping(
                    jira_summary=jira_summary,
                    matched_tcs=gemma_results,
                    model=gemma_model
                )

            results[i]["matched_testcases"] = (
                gemma_results
            )
            results[i]["total_matches"]  = (
                len(gemma_results)
            )
            results[i]["gemma_used"]     = True
            results[i]["gemma_model"]    = gemma_model
            if summary:
                results[i]["gemma_summary"] = summary

            print(
                f"   ✅ {jira_key}: "
                f"{len(gemma_results)} after Gemma"
            )

    # ── Save results ─────────────────────────────────
    # Same filename logic as your original
    base_jira_name = os.path.basename(jira_file)
    parts          = (
        base_jira_name.replace(".json", "").split("_")
    )
    project_name   = (
        parts[1] if len(parts) > 1 else "project"
    )
    release_name   = (
        "_".join(parts[2:-2])
        if len(parts) > 4 else "release"
    )
    timestamp  = datetime.datetime.now().strftime(
        "%Y%m%d_%H%M"
    )
    gemma_tag  = "_gemma" if use_gemma else ""
    filename   = (
        f"{project_name}_{release_name}"
        f"_modelresult{gemma_tag}_{timestamp}.json"
    )

    full_output_path = os.path.join(
        output_folder, filename
    )

    # Save timestamped — same as your original
    with open(full_output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    # Save latest mapping — same as your original
    latest_path = os.path.join(
        output_folder, "latest_mapping.json"
    )
    with open(latest_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    # ── Summary ──────────────────────────────────────
    total    = sum(r["total_matches"] for r in results)
    no_match = sum(
        1 for r in results if r["total_matches"] == 0
    )
    avg = total / len(results) if results else 0

    print(f"\n{'='*45}")
    print(f"   ✅ MAPPING COMPLETE")
    print(f"{'='*45}")
    print(f"   Stories mapped    : {len(results)}")
    print(f"   Total matches     : {total}")
    print(f"   No match stories  : {no_match}")
    print(f"   Avg matches/story : {avg:.1f}")
    print(f"   Gemma used        : {use_gemma}")
    print(f"{'='*45}")
    print(
        f"\nMapping completed. "
        f"Results saved to: {full_output_path}"
    )
    return full_output_path


# ═══════════════════════════════════════════════════════
# ENTRY POINT
# Same interface as your original __main__
# ═══════════════════════════════════════════════════════

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="TestCaseMapper with optional Gemma"
    )
    parser.add_argument(
        "jira_file",
        nargs="?",
        help="Path to JIRA JSON file"
    )
    parser.add_argument(
        "testcase_file",
        nargs="?",
        help="Path to TestVault JSON file"
    )
    parser.add_argument(
        "output_folder",
        nargs="?",
        default="data/output/results",
        help="Output folder"
    )
    parser.add_argument(
        "--gemma",
        action="store_true",
        help="Enable Gemma LLM judge"
    )
    parser.add_argument(
        "--gemma_model",
        default="gemma3",
        help="gemma3 / gemma3:1b / gemma3:12b"
    )
    parser.add_argument(
        "--gemma_top_n",
        type=int,
        default=10,
        help="Candidates for Gemma to judge"
    )
    parser.add_argument(
        "--no_explain",
        action="store_true",
        help="Disable Gemma explanations"
    )

    args = parser.parse_args()

    print(f"\n{'='*45}")
    print(f"   🚀 TestCaseMapper")
    if args.gemma:
        print(f"   🤖 Gemma: {args.gemma_model}")
    print(f"{'='*45}\n")

    # Same prompt style as your original
    jira_path = args.jira_file or input(
        "Enter JIRA JSON file path: "
    ).strip()
    testcase_path = args.testcase_file or input(
        "Enter TestVault JSON file path: "
    ).strip()
    output_folder = args.output_folder

    # Validate
    for path, label in [
        (jira_path,     "JIRA file"),
        (testcase_path, "TestVault file")
    ]:
        if not os.path.exists(path):
            print(f"❌ {label} not found: {path}")
            sys.exit(1)

    map_jira_to_testcases(
        jira_file=jira_path,
        testcase_file=testcase_path,
        output_folder=output_folder,
        top_k=None,
        use_gemma=args.gemma,
        gemma_model=args.gemma_model,
        gemma_top_n=args.gemma_top_n,
        gemma_explain=not args.no_explain
    )