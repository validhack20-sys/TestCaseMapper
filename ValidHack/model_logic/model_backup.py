import json
import os
from sentence_transformers import SentenceTransformer, util
import datetime

def map_jira_to_testcases(jira_file, testcase_file, output_folder="results", top_k=None, threshold=0.7):
    # Load JIRA items
    with open(jira_file, "r") as f:
        jira_items = json.load(f)

    # Load TestVault cases (with ID and name)
    with open(testcase_file, "r") as f:
        testcases = json.load(f)

    # Extract JIRA summaries and keys
    jira_texts = [item["summary"] for item in jira_items]
    jira_keys = [item["key"] for item in jira_items]

    # Extract test case names and IDs for embedding
    testcase_names = [item["name"] for item in testcases]
    testcase_ids = [item["id"] for item in testcases]

    print(" Loading semantic model...")
    model = SentenceTransformer("BAAI/bge-base-en-v1.5")

    jira_embeddings = model.encode(jira_texts, convert_to_tensor=True)
    testcase_embeddings = model.encode(testcase_names, convert_to_tensor=True)

    results = []

    for idx, (jira_summary, jira_emb) in enumerate(zip(jira_texts, jira_embeddings)):
        scores = util.cos_sim(jira_emb, testcase_embeddings)[0]

        matched = [
            {
                "id": testcase_ids[i],
                "title": testcase_names[i],
                "score": round(float(score), 3)
            }
            for i, score in enumerate(scores) if score >= threshold
        ]

        # top_matches = sorted(matched, key=lambda x: x["score"], reverse=True)[:top_k]

        top_matches = sorted(matched, key=lambda x: x["score"], reverse=True)
        # Apply top_k if specified
        if top_k is not None:
            top_matches = top_matches[:top_k]

        results.append({
            "jira_key": jira_keys[idx],
            "jira_summary": jira_summary,
            "matched_testcases": top_matches
        })

    # Generate timestamped filename with project and release extracted
    base_jira_name = os.path.basename(jira_file)
    parts = base_jira_name.replace(".json", "").split("_")
    project_name = parts[1] if len(parts) > 1 else "project"
    #release_name = parts[2] if len(parts) > 2 else "release"
    release_name = "_".join(parts[2:-2]) if len(parts) > 4 else "release"

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    filename = f"{project_name}_{release_name}_modelresult_{timestamp}.json"

    os.makedirs(output_folder, exist_ok=True)
    full_output_path = os.path.join(output_folder, filename)

    # Save detailed result
    with open(full_output_path, "w") as f:
        json.dump(results, f, indent=2)

    # Also save as latest_mapping.json
    latest_path = os.path.join(output_folder, "latest_mapping.json")
    with open(latest_path, "w") as f:
        json.dump(results, f, indent=2)

    print(f"Mapping completed. Results saved to: {full_output_path}")
    return full_output_path

# Run manually if needed
if __name__ == "__main__":
    print("hi")
    jira_path = input("Enter JIRA JSON file path: ").strip()
    testcase_path = input("Enter TestVault JSON file path: ").strip()
    map_jira_to_testcases(jira_path, testcase_path)


