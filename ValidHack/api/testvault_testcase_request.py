import os
import json
import requests
import sys
from urllib.parse import urlencode
from bs4 import BeautifulSoup   
# --- Input ---
search_term = sys.argv[1] if len(sys.argv) > 1 else input("Enter keyword: ").strip()
#ANTA

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
COOKIES_FILE = os.path.join(SCRIPT_DIR, "..", "data", "output", "cookies.json")

# --- Session with cookies ---
session = requests.Session()
if os.path.exists(COOKIES_FILE):
    with open(COOKIES_FILE, "r") as f:
        cookies = json.load(f)
else:
    cookies_env = os.environ.get("TESTVAULT_COOKIES", "")
    if not cookies_env:
        raise RuntimeError("No cookies.json found and TESTVAULT_COOKIES env variable is not set")
    cookies = json.loads(cookies_env)
for cookie in cookies:
    if "domain" in cookie:
        session.cookies.set(cookie["name"], cookie["value"], domain=cookie["domain"])

print(f"Searching for feature IDs with keyword: {search_term}")

# --- API 1: FilterFeature ---
feature_url = "https://testvault.dell.com/TestCaseLibrary/FilterFeature"
feature_payload = {
    "text": search_term,
    "filter": {
        "filters": [
            {
                "value": search_term,
                "field": "Text",
                "operator": "contains",
                "ignoreCase": True
            }
        ],
        "logic": "and"
    }
}
headers_json = {"Content-Type": "application/json", "Accept": "application/json"}
response = session.post(feature_url, headers=headers_json, json=feature_payload)

try:
    feature_result = response.json()
    # print("Feature API result:", json.dumps(feature_result, indent=2))  # debug
    print(f"feature results, {feature_result}")
    print(f"Feature API returned {len(feature_result)} items")
except Exception as e:
    print("Failed to parse feature response:", e)
    feature_result = []

feature_ids = [item.get("Value") for item in feature_result if item.get("Value")]
print(f"feature_ids are: {feature_ids}")
if not feature_ids:
    print("No feature IDs found, exiting.")
    exit()

print(f"Found {len(feature_ids)} feature IDs: {feature_ids}")

# --- API 2: GetResultFilterTestCase ---
testcase_url = "https://testvault.dell.com/TestCaseLibrary/GetResultFilterTestCase"
headers_form = {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"}
base_params = {
    "filter[HasOwner]": 0,
    "filter[IsFromTagList][]": "False",
    "filter[TestCaseTypeIdList][]": [1, 2, 3, 4, 5],
    "filter[TestCaseStateIdList][]": 2,
    "filter[TestCaseLevelIdList][]": ["3_1", "1_1", "2_1", "3_0", "1_0", "2_0"],
    "filter[ConfigColumnLoadList][]": [
        "IDVersion", "TestCaseName", "TestCaseLevelName", "TestCaseType",
        "OwnerName", "TotalRunTimes", "TestCaseState", "TCPriorityScore",
        "ConfidenceLevelScore", "TestCaseApprovalStatus", "TagName", "TestCaseSummary"
    ],
    "paging[PageNumber]": 1,
    "paging[PageSize]": 500,
    "paging[TimeZoneClient]": "+05:30"
}

def encode_payload(fid):
    params = base_params.copy()
    params["filter[FeatureIdList][]"] = str(fid)
    return urlencode(params, doseq=True)

testcases = []
for fid in feature_ids:
    print(f"Fetching test cases for FeatureId {fid}...")
    try:
        encoded = encode_payload(fid)
        res = session.post(testcase_url, headers=headers_form, data=encoded)
        data = res.json()
        #print("TestCase API result:", json.dumps(data, indent=2))  # debug
        tc_list = data.get("Result", {}).get("TestCaseList", [])
        print(f"Found {len(tc_list)} test cases")
        for item in tc_list:
            tc_id = item.get("TestCaseId")
            tc_version = item.get("TestCaseVersion")
            tc_name = item.get("TestCaseName")
            tc_summary = item.get("TestCaseSummary")
            tc_tag = item.get("TagName")
            if tc_id and tc_version:
                testcases.append({
                    "id": str(tc_id),
                    "version": tc_version,
                    "name": tc_name,
                    "summary": tc_summary,
                    "tag": tc_tag
                })
    except Exception as e:
        print(f"Error for FeatureId {fid}: {e}")
        print(res.text)

print(f"Total test cases collected: {len(testcases)}")

# --- API 3: GetTestCaseTestStep ---
steps_url = "https://testvault.dell.com/TestCaseLibrary/GetTestCaseTestStep"
headers_steps = {"Accept": "application/json"}

def flatten_html(html_text):
    if not html_text:
        return ""
    soup = BeautifulSoup(html_text, "html.parser")
    return soup.get_text(separator="\n", strip=True)

for tc in testcases:
    print(f"Fetching steps for TestCase {tc['id']} (v{tc['version']})...")
    params = {
        "testCaseId": tc["id"],
        "version": tc["version"],
        "testCaseLevelId": "1"
    }
    res = session.get(steps_url, headers=headers_steps, params=params)
    try:
        steps_data = res.json()
        steps = []
        for step in steps_data:
            steps.append({
                "stepNo": step.get("TestCaseStepNo"),
                "procedure": flatten_html(step.get("Procedure")),
                "expectedOutcome": flatten_html(step.get("ExpectedOutCome"))
            })
        tc["steps"] = steps
        print(f"{len(steps)} steps fetched")
    except Exception as e:
        print(f"Failed to parse steps for TestCase {tc['id']}: {e}")
        print(res.text)
        tc["steps"] = []

# --- Save consolidated output ---
output_path = os.path.join(SCRIPT_DIR, "..", "data", "output", f"TESTVAULT_{search_term}.json")
with open(output_path, "w") as f:
    json.dump(testcases, f, indent=2)

print(f"\nPipeline complete. Consolidated JSON saved to: {output_path}")




# import os
# import json
# import requests
# import sys
# from urllib.parse import urlencode
# from bs4 import BeautifulSoup   

# # --- Input ---
# search_term = sys.argv[1] if len(sys.argv) > 1 else input("Enter keyword: ").strip()

# SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
# COOKIES_FILE = os.path.join(SCRIPT_DIR, "..", "data", "output", "cookies.json")

# # --- ✅ SESSION WITH PROPER COOKIES ---
# session = requests.Session()

# with open(COOKIES_FILE, "r") as f:
#     cookies = json.load(f)

# for cookie in cookies:
#     session.cookies.set(
#         name=cookie.get("name"),
#         value=cookie.get("value"),
#         domain=cookie.get("domain"),
#         path=cookie.get("path", "/")
#     )

# print(f"🔍 Searching for feature IDs with keyword: {search_term}")

# # --- API 1: FilterFeature ---
# feature_url = "https://testvault.dell.com/TestCaseLibrary/FilterFeature"

# feature_payload = {
#     "text": search_term,
#     "filter": {
#         "filters": [
#             {
#                 "value": search_term,
#                 "field": "Text",
#                 "operator": "contains",
#                 "ignoreCase": True
#             }
#         ],
#         "logic": "and"
#     }
# }

# headers_json = {
#     "Content-Type": "application/json",
#     "Accept": "application/json",
#     "X-Requested-With": "XMLHttpRequest"   # 🔥 IMPORTANT
# }

# response = session.post(feature_url, headers=headers_json, json=feature_payload)

# try:
#     feature_result = response.json()
#     print(f"✅ Feature API returned {len(feature_result)} items")
# except Exception as e:
#     print("❌ Failed to parse feature response:", e)
#     print(response.text)
#     feature_result = []

# feature_ids = [item.get("Value") for item in feature_result if item.get("Value")]

# if not feature_ids:
#     print("❌ No feature IDs found, exiting.")
#     exit()

# print(f"✅ Found {len(feature_ids)} feature IDs: {feature_ids}")

# # --- API 2: Get Testcases ---
# testcase_url = "https://testvault.dell.com/TestCaseLibrary/GetResultFilterTestCase"

# headers_form = {
#     "Content-Type": "application/x-www-form-urlencoded",
#     "Accept": "application/json",
#     "X-Requested-With": "XMLHttpRequest"   # 🔥 IMPORTANT
# }

# base_params = {
#     "filter[HasOwner]": 0,
#     "filter[IsFromTagList][]": "False",
#     "filter[TestCaseTypeIdList][]": [1, 2, 3, 4, 5],
#     "filter[TestCaseStateIdList][]": 2,
#     "filter[TestCaseLevelIdList][]": ["3_1", "1_1", "2_1", "3_0", "1_0", "2_0"],
#     "filter[ConfigColumnLoadList][]": [
#         "IDVersion", "TestCaseName", "TestCaseLevelName", "TestCaseType",
#         "OwnerName", "TotalRunTimes", "TestCaseState", "TCPriorityScore",
#         "ConfidenceLevelScore", "TestCaseApprovalStatus", "TagName", "TestCaseSummary"
#     ],
#     "paging[PageNumber]": 1,
#     "paging[PageSize]": 500,
#     "paging[TimeZoneClient]": "+05:30"
# }

# def encode_payload(fid):
#     params = base_params.copy()
#     params["filter[FeatureIdList][]"] = str(fid)
#     return urlencode(params, doseq=True)

# testcases = []

# for fid in feature_ids:
#     print(f"\n📦 Fetching test cases for FeatureId {fid}...")

#     try:
#         encoded = encode_payload(fid)

#         res = session.post(testcase_url, headers=headers_form, data=encoded)

#         print("Status:", res.status_code)
#         print("Response sample:", res.text[:300])   # 🔥 DEBUG

#         data = res.json()

#         tc_list = data.get("Result", {}).get("TestCaseList", [])

#         print(f"✅ Found {len(tc_list)} test cases")

#         for item in tc_list:
#             tc_id = item.get("TestCaseId")
#             tc_version = item.get("TestCaseVersion")

#             if tc_id and tc_version:
#                 testcases.append({
#                     "id": str(tc_id),
#                     "version": tc_version,
#                     "name": item.get("TestCaseName"),
#                     "summary": item.get("TestCaseSummary"),
#                     "tag": item.get("TagName")
#                 })

#     except Exception as e:
#         print(f"❌ Error for FeatureId {fid}: {e}")
#         print(res.text)

# print(f"\n✅ Total test cases collected: {len(testcases)}")

# # --- 🚨 SAFETY CHECK (NO CRASH) ---
# if len(testcases) == 0:
#     print("⚠️ No testcases found. Exiting safely.")
#     exit()

# # --- API 3: Fetch Steps ---
# steps_url = "https://testvault.dell.com/TestCaseLibrary/GetTestCaseTestStep"

# def flatten_html(html_text):
#     if not html_text:
#         return ""
#     soup = BeautifulSoup(html_text, "html.parser")
#     return soup.get_text(separator="\n", strip=True)

# for tc in testcases:
#     print(f"🔎 Fetching steps for TestCase {tc['id']}...")

#     params = {
#         "testCaseId": tc["id"],
#         "version": tc["version"],
#         "testCaseLevelId": "1"
#     }

#     res = session.get(steps_url, params=params)

#     try:
#         steps_data = res.json()

#         tc["steps"] = [
#             {
#                 "stepNo": step.get("TestCaseStepNo"),
#                 "procedure": flatten_html(step.get("Procedure")),
#                 "expectedOutcome": flatten_html(step.get("ExpectedOutCome"))
#             }
#             for step in steps_data
#         ]

#         print(f"✅ {len(tc['steps'])} steps fetched")

#     except Exception as e:
#         print(f"❌ Failed to fetch steps for {tc['id']}: {e}")
#         tc["steps"] = []

# # --- Save Output ---
# output_path = os.path.join(SCRIPT_DIR, "..", "data", "output", f"TESTVAULT_{search_term}.json")

# with open(output_path, "w") as f:
#     json.dump(testcases, f, indent=2)

# print(f"\n🎉 Pipeline complete. JSON saved to: {output_path}")