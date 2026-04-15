 AI-Powered JIRA-TestVault Mapper

An intelligent, end-to-end web platform to automatically map JIRA user stories to TestVault test cases using semantic AI models, streamlining test plan creation.


A). Project Setup

1. download the Repository

cd <project-folder>

2. Create Virtual Environment

python -m venv newVirtualEnv
source newVirtualEnv/bin/activate  # or `newVirtualEnv\Scripts\activate` on Windows

3. Install Dependencies

pip install -r requirements.txt



B).Run the Application

cd server
python app.py

Visit: http://localhost:5000 in your browser.




C).Folder Structure

project-root/
├── auth/
│   └── testvault_login_and_save_cookies.py     # Automates TestVault login and cookie saving
├── api/
│   ├── jira_ust_request.py                     # Pulls JIRA USTs based on project/release
│   └── testvault_testcase_request.py           # Fetches TestVault test cases for a project
├── data/
│   ├── input/
│   │   └── user_config.json                    # Stores user email and preferences
│   └── output/
│       └── [intermediate generated files]      # Not used anymore for final output
├── results/                                    # Final mapped results are saved here
│   ├── latest_mapping.json
│   └── <project>_<release>_modelresult_<timestamp>.json
├── frontend/
│   ├── index.html                              # Email input
│   ├── home.html                               # Navigation
│   ├── projectName.html                        # Project & release input
│   ├── finalResult.html                        # Displays mapping results
│   └── [CSS/JS if needed]
├── model_logic/
│   └── model.py                                # Main logic to match USTs to test cases
├── Webdriver/
│   └── msedgedriver.exe                        # For Selenium automation
├── server/
│   └── app.py                                  # Flask backend handling full flow
├── requirements.txt                            # Python dependencies
└── main.py                                     # (Optional entry script if needed)





📌 How It Works

🔐 1. Login with Email

Email is submitted from index.html

Backend saves email in config and runs TestVault login script via Selenium

🧩 2. Select Project and Release

From projectName.html, user selects:

JIRA Project Key (e.g. ANTA)

Release (e.g. DPAIS 1.1)

Backend runs:

jira_ust_request.py — pulls USTs from JIRA

testvault_testcase_request.py — fetches test cases

🧠 3. AI Model Mapping

model.py runs BGE model to:

Embed USTs and test cases

Compute similarity

Select top matching test cases with threshold + score

Result is saved as:

results/PROJECT_RELEASE_modelresult_TIMESTAMP.json

Copied to results/latest_mapping.json

📊 4. View Results

finalResult.html fetches latest_mapping.json

Displays accordion of USTs and their matched test cases with ID + Title + Score

✅ 5. Create Test Plan (Final Step)

Button on finalResult.html triggers test plan creation in TestVault

Uses mapping data to generate plans automatically

💡 Project Goals

Minimize manual test planning

Use AI to smartly link development and QA

Seamless UI + Backend integration

Fully modular and maintainable




📧 Contributors

CM Nithyashree – Nithyashree.Cm@dell.com

M Tharun Kumar – Mallakunta.TharunKumar@dell.com

B Sachin – Sachin.Bhulla@dell.com