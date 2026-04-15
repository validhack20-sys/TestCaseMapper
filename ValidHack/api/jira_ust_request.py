import os
import json
import requests
import urllib3
import sys
import re

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_DIR = os.path.join(SCRIPT_DIR, "..", "data", "input")
OUTPUT_DIR = os.path.join(SCRIPT_DIR, "..", "data", "output")
os.makedirs(INPUT_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

JIRA_TOKEN = os.environ.get("JIRA_TOKEN")
if not JIRA_TOKEN:
    CONFIG_PATH = os.path.join(INPUT_DIR, "env.json")
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r") as f:
            config = json.load(f)
        JIRA_TOKEN = config.get("JIRA_TOKEN")
if not JIRA_TOKEN:
    raise ValueError("JIRA_TOKEN not found in environment variables or env.json")

# Get args from command line
project_key = sys.argv[1]
fix_version = sys.argv[2]

# project_key = "ANTA"
# fix_version = "DPAIS 1.1"

safe_fix_version = fix_version.replace(" ", "_").replace("/", "_").replace("\\", "_")
if safe_fix_version.lower() in ["nil", ""]:
    safe_fix_version = "no_version"

RAW_JIRA_PATH = os.path.join(OUTPUT_DIR, f"JIRA_{project_key}_{safe_fix_version}_raw_issues.json")
MODEL_INPUT_PATH = os.path.join(OUTPUT_DIR, f"JIRA_{project_key}_{safe_fix_version}_model_input.json")

base_url = "https://jira.cpg.dell.com/rest/api/2/search"
headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {JIRA_TOKEN}"
}

if fix_version.lower() in ["nil", ""]:
    jql_query = f'project={project_key} AND issuetype=Story ORDER BY priority DESC, updated DESC'
else:
    jql_query = f'project={project_key} AND issuetype=Story AND fixVersion="{fix_version}" ORDER BY priority DESC, updated DESC'

print(f"The fix_version we executed {fix_version}")
print(f"The project key we executed {project_key}")
print(f"The query we executed {jql_query}")


start_at = 0
max_results = 100
all_issues = []

print("Fetching issues from JIRA...")

while True:
    params = {
        "jql": jql_query,
        "startAt": start_at,
        "maxResults": max_results
    }

    response = requests.get(base_url, headers=headers, params=params, verify=False)

    if response.status_code != 200:
        print(f"Failed to fetch data. Status code: {response.status_code}")
        print("Response:", response.text)
        break

    page = response.json()
    issues = page.get("issues", [])
    if not issues:
        break

    all_issues.extend(issues)
    start_at += max_results

print(f"Fetched {len(all_issues)} issues total.")

with open(RAW_JIRA_PATH, "w", encoding="utf-8") as f:
    json.dump(all_issues, f, indent=2)
print(f"Raw issues saved to: {RAW_JIRA_PATH}")

extracted_issues = []
for issue in all_issues:
    fields = issue.get("fields", {})
    key = issue.get("key", "N/A")
    summary = fields.get("summary", "")
    description = fields.get("description", "") 
    if description is None:
        description = "No description provided"  #if story doesnt have description
    else:
        description = re.sub(r'\s+', ' ', description).strip() #strip whitespace/markup

    extracted_issues.append({
        "key": key,
        "summary": summary,
        "description": description
    })

with open(MODEL_INPUT_PATH, "w", encoding="utf-8") as f:
    json.dump(extracted_issues, f, indent=2)
print(f"Model input saved to: {MODEL_INPUT_PATH}")


