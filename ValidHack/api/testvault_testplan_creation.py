import requests
import os
import json

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
COOKIES_FILE = os.path.join(SCRIPT_DIR, "..", "data", "output", "cookies.json")

session = requests.Session()
with open(COOKIES_FILE, "r") as f:
    cookies = json.load(f)
for cookie in cookies:
    if "domain" in cookie:
        session.cookies.set(cookie["name"], cookie["value"], domain=cookie["domain"])

create_plan_url = "https://testvault.dell.com/TestPlanManagement/CreateTestPlan"

create_plan_payload = {
    "TestPlanName": "Nithya_validhack_plan12345",
    "PhaseID": "",
    "CategoryID": "1",
    "IsAllowUpdateThroughAPI": "false",
    "IsAndCondition": "false",
    "ListTestCaseID[]": ["231994", "231960", "231994", "231960", "231960", "231960"],
    "PriorityScoreFrom": "",
    "PriorityScoreTo": "",
    "FTCIsAndOrCondition": "False",
    "FTCPriorityScoreFrom": "",
    "FTCPriorityScoreTo": ""
}

headers_form = {
    "Content-Type": "application/x-www-form-urlencoded",
    "Accept": "application/json"
}

session = requests.Session()
response = session.post(create_plan_url, data=create_plan_payload, headers=headers_form)

print("Status Code:", response.status_code)
print("Response:", response.text)

