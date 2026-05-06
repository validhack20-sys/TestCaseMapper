"""
gemma_reranker.py
─────────────────
Gemma LLM judge for TestCaseMapper.

Requires Ollama installed: https://ollama.com

Usage:
  ollama pull gemma3
  ollama pull gemma3:1b  # for faster inference
"""

import subprocess
import json
import sys


def validate_ollama_setup(model: str = "gemma3") -> bool:
    """
    Check if Ollama is running and model is available.
    """
    try:
        # Check if ollama is installed
        result = subprocess.run(
            ["ollama", "--version"],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode != 0:
            print("❌ Ollama not found. Install from https://ollama.com")
            return False

        # Check if model is available
        result = subprocess.run(
            ["ollama", "list"],
            capture_output=True,
            text=True,
            timeout=10
        )
        if result.returncode != 0:
            print("❌ Ollama list failed. Is Ollama running?")
            return False

        models = result.stdout.lower()
        if model.lower() not in models:
            print(f"⚠️  Model '{model}' not found. Run: ollama pull {model}")
            return False

        print(f"✅ Ollama + {model} ready")
        return True

    except FileNotFoundError:
        print("❌ Ollama not installed. Install from https://ollama.com")
        return False
    except subprocess.TimeoutExpired:
        print("❌ Ollama not responding")
        return False
    except Exception as e:
        print(f"❌ Ollama check failed: {e}")
        return False


def _ollama_chat(
    prompt: str,
    model: str = "gemma3",
    system: str = None
) -> str:
    """
    Run a single Ollama chat request.
    """
    cmd = ["ollama", "run", model, prompt]
    if system:
        cmd = ["ollama", "run", model, "--system", system, prompt]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120
        )
        if result.returncode != 0:
            print(f"❌ Ollama error: {result.stderr}")
            return ""
        return result.stdout.strip()
    except subprocess.TimeoutExpired:
        print("❌ Ollama request timed out")
        return ""
    except Exception as e:
        print(f"❌ Ollama request failed: {e}")
        return ""


def gemma_rerank_candidates(
    jira_key: str,
    jira_text: str,
    candidates: list,
    tc_texts: dict,
    tc_names: dict,
    model: str = "gemma3",
    top_n: int = 10,
    explain: bool = True,
    min_score: float = 0.3
) -> list:
    """
    Use Gemma to re-rank and filter candidates.

    Returns list of candidates with updated scores and optional explanations.
    """
    if not candidates:
        return []

    # Build prompt with all candidates
    candidates_text = "\n\n".join([
        f"{i+1}. ID: {c['id']} | Title: {c['title']} | Score: {c['score']:.3f}"
        for i, c in enumerate(candidates[:top_n])
    ])

    system_prompt = (
        "You are a QA expert. Rate how well each test case matches the JIRA story. "
        "Return JSON: [{\"id\": \"...\", \"score\": 0.0-1.0, \"reason\": \"...\"}]"
    )

    user_prompt = f"""JIRA Story:
{jira_key}: {jira_text}

Candidate Test Cases:
{candidates_text}

Rate each test case (0.0 = no match, 1.0 = perfect match).
Return ONLY JSON array with id, score, and reason."""

    response = _ollama_chat(user_prompt, model, system_prompt)

    if not response:
        print(f"⚠️  {jira_key}: Gemma rerank failed, using original scores")
        return candidates[:top_n]

    # Parse JSON response
    try:
        # Try to extract JSON from response
        start = response.find("[")
        end = response.rfind("]") + 1
        if start == -1 or end == 0:
            raise ValueError("No JSON array found")

        json_str = response[start:end]
        gemma_results = json.loads(json_str)

        # Merge with original candidates
        gemma_map = {r["id"]: r for r in gemma_results}
        final_results = []

        for c in candidates[:top_n]:
            tc_id = c["id"]
            if tc_id in gemma_map:
                g = gemma_map[tc_id]
                result = {
                    "id": tc_id,
                    "title": c["title"],
                    "score": round(g["score"], 4),
                    "semantic_score": c.get("semantic_score", 0.0),
                }
                if explain and "reason" in g:
                    result["gemma_reason"] = g["reason"]
                if g["score"] >= min_score:
                    final_results.append(result)
            elif c["score"] >= min_score:
                # Keep original if Gemma didn't rate it
                final_results.append(c)

        return sorted(final_results, key=lambda x: x["score"], reverse=True)

    except Exception as e:
        print(f"⚠️  {jira_key}: Failed to parse Gemma response: {e}")
        return candidates[:top_n]


def gemma_summarize_mapping(
    jira_summary: str,
    matched_tcs: list,
    model: str = "gemma3"
) -> str:
    """
    Generate a human-readable summary of the mapping.
    """
    if not matched_tcs:
        return ""

    tc_list = "\n".join([
        f"- {tc['title']} (score: {tc['score']:.3f})"
        for tc in matched_tcs[:5]
    ])

    prompt = f"""JIRA Story: {jira_summary}

Matched Test Cases:
{tc_list}

Summarize this mapping in 1-2 sentences. Focus on the key test cases selected."""

    return _ollama_chat(prompt, model)
