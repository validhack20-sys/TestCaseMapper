import os
import json
import requests
import sys
from urllib.parse import urlencode

search_term = sys.argv[1] if len(sys.argv) > 1 else input("Enter keyword: ").strip()
#ANTA

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
COOKIES_FILE = os.path.join(SCRIPT_DIR, "..", "data", "output", "cookies.json")

session = requests.Session()
with open(COOKIES_FILE, "r") as f:
    cookies = json.load(f)
for cookie in cookies:
    if "domain" in cookie:
        session.cookies.set(cookie["name"], cookie["value"], domain=cookie["domain"])

# First API call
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
headers_json = {
    "Content-Type": "application/json",
    "Accept": "application/json"
}
response = session.post(feature_url, headers=headers_json, json=feature_payload)

try:
    feature_result = response.json()
except Exception as e:
    print("Failed to parse feature response:", e)
    feature_result = []

feature_ids = []
if isinstance(feature_result, list):
    for item in feature_result:
        fid = item.get("Value")
        if fid:
            feature_ids.append(fid)

if not feature_ids:
    print("No feature IDs found, skipping second API call")
    exit()

testcase_url = "https://testvault.dell.com/TestCaseLibrary/GetResultFilterTestCase"
headers_form = {
    "Content-Type": "application/x-www-form-urlencoded",
    "Accept": "application/json"
}
base_params = {
    "filter[HasOwner]": 0,
    "filter[IsFromTagList][]": "False",
    "filter[TestCaseTypeIdList][]": [1, 2, 3, 4, 5],
    "filter[TestCaseStateIdList][]": 2,
    "filter[TestCaseLevelIdList][]": ["3_1", "1_1", "2_1", "3_0", "1_0", "2_0"],
    "filter[ConfigColumnLoadList][]": [
        "IDVersion", "TestCaseName", "TestCaseLevelName", "TestCaseType",
        "OwnerName", "TotalRunTimes", "TestCaseState", "TCPriorityScore",
        "ConfidenceLevelScore", "TestCaseApprovalStatus" ,"TagName", "TestCaseSummary"
    ],
    "paging[PageNumber]": 1,
    "paging[PageSize]": 500,
    "paging[TimeZoneClient]": "+05:30"
}

def encode_payload(fid):
    params = base_params.copy()
    params["filter[FeatureIdList][]"] = str(fid)
    return urlencode(params, doseq=True)

all_testcase_names = []

for fid in feature_ids:
    try:
        encoded = encode_payload(fid)
        res = session.post(testcase_url, headers=headers_form, data=encoded)
        data = res.json()
        for item in data.get("Result", {}).get("TestCaseList", []):
            name = item.get("TestCaseName")
            tc_id = item.get("TestCaseId")
            if name and tc_id:
                all_testcase_names.append({"id": str(tc_id), "name": name})
    except Exception as e:
        print(f"Error for FeatureId {fid}: {e}")
        print(res.text)

output_path = os.path.join(SCRIPT_DIR, "..", "data", "output", f"TESTVAULT_{search_term}.json")
with open(output_path, "w") as f:
    json.dump(all_testcase_names, f, indent=2)
print(f"\nTest case names saved to: {output_path}")
