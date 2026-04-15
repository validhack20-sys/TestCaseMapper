import json
import os
import datetime
from sentence_transformers import SentenceTransformer, util


def map_jira_to_testcases(
    jira_file,
    testcase_file,
    output_folder="results",
    top_k=None,
    threshold=0.75
):
    # Load JIRA items
    with open(jira_file, "r", encoding="utf-8") as f:
        jira_items = json.load(f)

    # Load TestVault cases
    with open(testcase_file, "r", encoding="utf-8") as f:
        testcases = json.load(f)

    # Prepare JIRA text (summary + description)
    jira_texts = [
        f"{item.get('summary', '')} {item.get('description', '')}".strip()
        for item in jira_items
    ]
    jira_keys = [item.get("key") for item in jira_items]
    jira_summaries = [item.get("summary") for item in jira_items]

    # Prepare Testcase text (name + summary + steps)
    testcase_texts = []
    testcase_ids = []
    testcase_names = []

    for tc in testcases:
        steps_text = " ".join(
            f"{step.get('procedure', '')} {step.get('expectedOutcome', '')}".strip()
            for step in tc.get("steps", [])
        ).strip()

        combined_text = f"{tc.get('name', '')} {tc.get('summary', '')} {steps_text}".strip()

        testcase_texts.append(combined_text)
        testcase_ids.append(tc.get("id"))
        testcase_names.append(tc.get("name"))

    print("Loading semantic model: IBM Granite Embedding (Multilingual)...")

    model = SentenceTransformer("ibm-granite/granite-embedding-278m-multilingual")  # [1](https://huggingface.co/ibm-granite/granite-embedding-278m-multilingual)

    # Generate embeddings
    jira_embeddings = model.encode(jira_texts, convert_to_tensor=True)
    testcase_embeddings = model.encode(testcase_texts, convert_to_tensor=True)

    results = []

    # For each JIRA item, compute cosine similarity with all testcases
    for idx, (jira_summary, jira_emb) in enumerate(zip(jira_summaries, jira_embeddings)):
        scores = util.cos_sim(jira_emb, testcase_embeddings)[0]

        matched = [
            {
                "id": testcase_ids[i],
                "title": testcase_names[i],
                "score": round(float(score), 3)
            }
            for i, score in enumerate(scores)
            if float(score) >= threshold
        ]

        # Sort matches by score (descending)
        top_matches = sorted(matched, key=lambda x: x["score"], reverse=True)

        # If top_k is specified, truncate results
        if top_k is not None:
            top_matches = top_matches[:top_k]

        results.append({
            "jira_key": jira_keys[idx],
            "jira_summary": jira_summary,
            "matched_testcases": top_matches
        })

    # Generate timestamped filename
    base_jira_name = os.path.basename(jira_file)
    parts = base_jira_name.replace(".json", "").split("_")

    project_name = parts[1] if len(parts) > 1 else "project"
    release_name = "_".join(parts[2:-2]) if len(parts) > 4 else "release"

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    filename = f"{project_name}_{release_name}_modelresult_{timestamp}.json"

    os.makedirs(output_folder, exist_ok=True)
    full_output_path = os.path.join(output_folder, filename)

    # Save results
    with open(full_output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    # Save latest mapping
    latest_path = os.path.join(output_folder, "latest_mapping.json")
    with open(latest_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print(f"Mapping completed. Results saved to: {full_output_path}")
    return full_output_path


if __name__ == "__main__":
    jira_path = input("Enter JIRA JSON file path: ").strip()
    testcase_path = input("Enter TestVault JSON file path: ").strip()
    map_jira_to_testcases(jira_path, testcase_path)