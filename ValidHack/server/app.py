# from flask import Flask, request, jsonify, redirect, send_from_directory
# from flask_cors import CORS
# import json
# import subprocess
# import os
# import sys


# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
# from model_logic.model import map_jira_to_testcases

# app = Flask(__name__, static_folder='../frontend', static_url_path='/')
# CORS(app)

# # ========== Serve Frontend HTML ==========
# @app.route('/')
# def serve_index():
#     return send_from_directory(app.static_folder, 'index.html')

# @app.route('/home')
# def serve_home():
#     return send_from_directory(app.static_folder, 'home.html')

# @app.route('/projectName')
# def serve_projectname():
#     return send_from_directory(app.static_folder, 'projectName.html')

# @app.route('/finalResult')
# def serve_final_result():
#     return send_from_directory(app.static_folder, 'finalResult.html')

# @app.route('/select')
# def serve_select():
#     return send_from_directory(app.static_folder, 'select.html')

# @app.route('/singleResult')
# def serve_single_result():
#     return send_from_directory(app.static_folder, 'singleResult.html')



# # ========== /run-login Endpoint ==========
# @app.route('/run-login', methods=['POST'])
# def run_login():
#     try:
#         data = request.get_json()
#         email = data.get("email", "").strip()

#         if "@dell" not in email:
#             return jsonify({"status": "error", "message": "Invalid email"}), 400

#         config_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "input", "user_config.json"))
#         with open(config_path, "w") as f:
#             json.dump({"email": email}, f)

#         script_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "auth", "testvault_login_and_save_cookies.py"))
#         result = subprocess.run([sys.executable, script_path], check=True)

#         if result.returncode == 0:
#             return jsonify({"status": "success"})
#         else:
#             return jsonify({"status": "error", "message": "Script failed"}), 500

#     except Exception as e:
#         return jsonify({"status": "error", "message": str(e)}), 500


# @app.route('/run-mapping', methods=['POST'])
# def run_mapping():

#     data = request.get_json()
#     project = data.get("project")
#     release = data.get("release")
#     print(f"my project {project}")
#     print(f"my release {release}")

#     if not project or not release:
#         return jsonify({"error": "Missing inputs"}), 400

#     try:
#         print("Running JIRA + TestVault scripts...")
#         base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

#         jira_script_path = os.path.join(base_dir, "api", "jira_ust_request.py")
#         testvault_script_path = os.path.join(base_dir, "api", "testvault_testcase_request.py")

#         subprocess.run([sys.executable, jira_script_path, project, release], check=True)
#         subprocess.run([sys.executable, testvault_script_path, project], check=True)

#         print("Running model mapping...")
#         jira_input = os.path.join(base_dir, "data", "output", f"JIRA_{project}_{release.replace(' ', '_')}_model_input.json")
#         testcase_input = os.path.join(base_dir, "data", "output", f"TESTVAULT_{project}.json")

#         result_path = map_jira_to_testcases(jira_input, testcase_input, output_folder=os.path.join(base_dir, "results"))

#         print("Model results saved to:", result_path)
#         return jsonify({"status": "success"}), 200

#     except subprocess.CalledProcessError as e:
#         print(f"Error running scripts: {e}")
#         return jsonify({"error": "Script execution failed"}), 500
#     except Exception as e:
#         print(f"General Error: {e}")
#         return jsonify({"error": str(e)}), 500



# # ========== API to serve model output JSON ==========
# @app.route('/api/final-mapping')
# def get_mapping_result():
#     try:
#         # Point directly to results/latest_mapping.json
#         result_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "results", "latest_mapping.json"))

#         with open(result_path, "r", encoding="utf-8") as f:
#             data = json.load(f)

#         return jsonify(data)
#     except Exception as e:
#         return jsonify({"error": str(e)}), 500


# # ========== API to serve testvault testplan  ==========
# @app.route("/create-testplan", methods=["POST"])
# def create_testplan():
#     try:
#         base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
#         script_path = os.path.join(base_dir, "api", "testvault_testplan_creation.py")

#         # Generate plan name from latest result file
#         result_folder = os.path.join(base_dir, "results")
#         files = [f for f in os.listdir(result_folder) if f.endswith(".json") and "_modelresult_" in f]
#         if not files:
#             return jsonify({"status": "error", "message": "No model result file found."}), 500

#         latest_file = max(files, key=lambda x: os.path.getctime(os.path.join(result_folder, x)))
#         plan_name = latest_file.replace(".json", "")

#         print("Launching test plan creation script...")
#         result = subprocess.run([sys.executable, script_path, plan_name], capture_output=True, text=True)

#         # print("stdout:", result.stdout)
#         # print("stderr:", result.stderr)
#         if result.stdout:
#             print("stdout:", result.stdout)
#         if result.stderr:
#             print("stderr:", result.stderr)

#         if result.returncode == 0:
#             return jsonify({"status": "success", "plan_name": plan_name}), 200
#         elif "No plan name or test cases" in result.stderr or "No test cases mapped" in result.stdout:
#             return jsonify({"status": "no_testcases"}), 200
#         else:
#             return jsonify({"status": "error", "message": result.stderr}), 500
#     except Exception as e:
#         print(f"Exception while creating test plan: {e}")
#         return jsonify({"status": "error", "message": str(e)}), 500



# # ========== finalized list of testcases for testplan ==========
# @app.route('/save-selected-testcases', methods=['POST'])
# def save_selected_testcases():
#     try:
#         data = request.get_json()
#         selected = data.get("selected", [])

#         structured = {}
#         for item in selected:
#             ust = item["ust"]
#             tc_id = item["testcase_id"]
#             structured.setdefault(ust, []).append(tc_id)

#         result_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "results"))
#         os.makedirs(result_dir, exist_ok=True)
#         selected_path = os.path.join(result_dir, "selected_testcases.json")

#         with open(selected_path, "w") as f:
#             json.dump(structured, f, indent=2)

#         return jsonify({"message": "Selected testcases saved", "path": selected_path})
#     except Exception as e:
#         return jsonify({"error": str(e)}), 500

# ========== finalized list of testcases for testplan ==========
# @app.route('/save-selected-testcases', methods=['POST'])
# def save_selected_testcases():
#     try:
#         data = request.get_json()
#         selected = data.get("selected", [])

#         structured = {}
#         for item in selected:
#             ust = item.get("ust")
#             tc_id = item.get("testcase_id")
#             if ust and tc_id:
#                 structured.setdefault(ust, []).append(tc_id)

#         result_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "results"))
#         os.makedirs(result_dir, exist_ok=True)
#         selected_path = os.path.join(result_dir, "selected_testcases.json")

#         with open(selected_path, "w") as f:
#             json.dump(structured, f, indent=2)

#         return jsonify({
#             "status": "success",
#             "message": "Selected testcases saved",
#             "path": selected_path
#         }), 200

#     except Exception as e:
#         return jsonify({
#             "status": "error",
#             "message": str(e)
#         }), 500

# # ========== finalized list of testcases for testplan ==========
# @app.route('/save-selected-testcases', methods=['POST'])
# def save_selected_testcases():
#     try:
#         data = request.get_json()
#         selected = data.get("selected", [])

#         structured = {}
#         for item in selected:
#             ust = item["ust"]
#             tc_entry = {
#                 "testcase_id": item["testcase_id"],
#                 "title": item.get("title", ""),
#                 "score": item.get("score", "")
#             }
#             structured.setdefault(ust, []).append(tc_entry)

#         result_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "results"))
#         os.makedirs(result_dir, exist_ok=True)
#         selected_path = os.path.join(result_dir, "selected_testcases.json")

#         with open(selected_path, "w") as f:
#             json.dump(structured, f, indent=2)

#         return jsonify({"status": "success", "message": "Selected testcases saved", "path": selected_path})
#     except Exception as e:
#         return jsonify({"status": "error", "error": str(e)}), 500


# # ========== Handle Single UST Mapping Request ==========
# @app.route("/run-single-mapping", methods=["POST"])
# def run_single_mapping():
#     try:
#         data = request.get_json()
#         project = data.get("project")
#         ust = data.get("ust")

#         if not project or not ust or not ust.get("key") or not ust.get("summary"):
#             return jsonify({"status": "error", "message": "Invalid project or UST format"}), 400

#         # Save single UST JSON
#         output_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "output", f"{project}_single_ust.json"))
#         with open(output_path, "w") as f:
#             json.dump([ust], f, indent=2)

#         # Fetch test cases
#         base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
#         testvault_script_path = os.path.join(base_dir, "api", "testvault_testcase_request.py")
#         subprocess.run([sys.executable, testvault_script_path, project], check=True)

#         # Run mapping
#         testcase_file = os.path.join(base_dir, "data", "output", f"TESTVAULT_{project}.json")
#         from model_logic.model import map_jira_to_testcases
#         result_path = map_jira_to_testcases(output_path, testcase_file)

#         with open(result_path, "r") as f:
#             results = json.load(f)

#         mapped = results[0]["matched_testcases"] if results else []

#         return jsonify({
#             "status": "success",
#             "mapped_testcases": mapped
#         })

#     except subprocess.CalledProcessError as e:
#         print(f"Script error: {e}")
#         return jsonify({"status": "error", "message": "Test case fetch or mapping script failed"}), 500
#     except Exception as e:
#         print(f"Exception: {e}")
#         return jsonify({"status": "error", "message": str(e)}), 500


# if __name__ == '__main__':
#     app.run(debug=True)



from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import json
import subprocess
import os
import sys

# Add root path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from model_logic.model import map_jira_to_testcases

app = Flask(__name__, static_folder='../frontend', static_url_path='/')
CORS(app)

# ================= FRONTEND ROUTES =================

@app.route('/')
def serve_index():
    return send_from_directory(app.static_folder, 'index.html')

@app.route('/home')
def serve_home():
    return send_from_directory(app.static_folder, 'home.html')

@app.route('/projectName')
def serve_projectname():
    return send_from_directory(app.static_folder, 'projectName.html')

@app.route('/finalResult')
def serve_final_result():
    return send_from_directory(app.static_folder, 'finalResult.html')

@app.route('/select')
def serve_select():
    return send_from_directory(app.static_folder, 'select.html')

@app.route('/singleResult')
def serve_single_result():
    return send_from_directory(app.static_folder, 'singleResult.html')


# ================= LOGIN =================

@app.route('/run-login', methods=['POST'])
def run_login():
    try:
        data = request.get_json()
        email = data.get("email", "").strip()

        if "@dell" not in email:
            return jsonify({"status": "error", "message": "Invalid email"}), 400

        config_path = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "data", "input", "user_config.json")
        )

        with open(config_path, "w") as f:
            json.dump({"email": email}, f)

        script_path = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "auth", "testvault_login_and_save_cookies.py")
        )

        result = subprocess.run([sys.executable, script_path], capture_output=True, text=True)

        print("LOGIN STDOUT:\n", result.stdout)
        print("LOGIN STDERR:\n", result.stderr)

        if result.returncode == 0:
            return jsonify({"status": "success"})
        else:
            return jsonify({"status": "error", "message": result.stderr}), 500

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ================= MAIN PIPELINE =================

@app.route('/run-mapping', methods=['POST'])
def run_mapping():
    try:
        data = request.get_json()

        project = data.get("project")            # JIRA
        project_name = data.get("projectName")   # TestVault
        release = data.get("release")

        print("\n===== INPUT RECEIVED =====")
        print(f"JIRA project: {project}")
        print(f"TestVault project name: {project_name}")
        print(f"Release: {release}")
        print("==========================\n")

        if not project or not release or not project_name:
            return jsonify({"error": "Missing inputs"}), 400

        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

        # -------- JIRA --------
        jira_script = os.path.join(base_dir, "api", "jira_ust_request.py")

        print("🚀 Running JIRA script...")
        jira_result = subprocess.run(
            [sys.executable, jira_script, project, release],
            capture_output=True,
            text=True
        )

        print("JIRA STDOUT:\n", jira_result.stdout)
        print("JIRA STDERR:\n", jira_result.stderr)

        # -------- TESTVAULT --------
        testvault_script = os.path.join(base_dir, "api", "testvault_testcase_request.py")

        print("🚀 Running TestVault script...")
        tv_result = subprocess.run(
            [sys.executable, testvault_script, project_name],  # 🔥 FIXED
            capture_output=True,
            text=True
        )

        print("TestVault STDOUT:\n", tv_result.stdout)
        print("TestVault STDERR:\n", tv_result.stderr)

        if "Total test cases collected: 0" in tv_result.stdout:
            return jsonify({"error": "No testcases found"}), 400

        # -------- MODEL --------
        print("🚀 Running model mapping...")

        jira_input = os.path.join(
            base_dir,
            "data",
            "output",
            f"JIRA_{project}_{release.replace(' ', '_')}_model_input.json"
        )

        testcase_input = os.path.join(
            base_dir,
            "data",
            "output",
            f"TESTVAULT_{project_name}.json"
        )

        result_path = map_jira_to_testcases(
            jira_input,
            testcase_input,
            output_folder=os.path.join(base_dir, "results")
        )

        print("✅ Model results saved to:", result_path)

        return jsonify({"status": "success"}), 200

    except Exception as e:
        print("🔥 ERROR:", str(e))
        return jsonify({"error": str(e)}), 500


# ================= FETCH FINAL RESULT =================

@app.route('/api/final-mapping')
def get_mapping_result():
    try:
        result_path = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "results", "latest_mapping.json")
        )

        with open(result_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        return jsonify(data)

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ================= CREATE TEST PLAN =================

@app.route("/create-testplan", methods=["POST"])
def create_testplan():
    try:
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        script_path = os.path.join(base_dir, "api", "testvault_testplan_creation.py")

        result_folder = os.path.join(base_dir, "results")
        files = [f for f in os.listdir(result_folder) if f.endswith(".json") and "_modelresult_" in f]

        if not files:
            return jsonify({"status": "error", "message": "No result file found"}), 500

        latest_file = max(files, key=lambda x: os.path.getctime(os.path.join(result_folder, x)))
        plan_name = latest_file.replace(".json", "")

        print("🚀 Creating test plan...")

        result = subprocess.run(
            [sys.executable, script_path, plan_name],
            capture_output=True,
            text=True
        )

        print("STDOUT:", result.stdout)
        print("STDERR:", result.stderr)

        if result.returncode == 0:
            return jsonify({"status": "success", "plan_name": plan_name}), 200
        else:
            return jsonify({"status": "error", "message": result.stderr}), 500

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ================= SAVE SELECTED TESTCASES =================

@app.route('/save-selected-testcases', methods=['POST'])
def save_selected_testcases():
    try:
        data = request.get_json()
        selected = data.get("selected", [])

        structured = {}

        for item in selected:
            ust = item["ust"]
            tc_entry = {
                "testcase_id": item["testcase_id"],
                "title": item.get("title", ""),
                "score": item.get("score", "")
            }
            structured.setdefault(ust, []).append(tc_entry)

        result_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "results"))
        os.makedirs(result_dir, exist_ok=True)

        selected_path = os.path.join(result_dir, "selected_testcases.json")

        with open(selected_path, "w") as f:
            json.dump(structured, f, indent=2)

        return jsonify({
            "status": "success",
            "path": selected_path
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ================= SINGLE UST =================

@app.route("/run-single-mapping", methods=["POST"])
def run_single_mapping():
    try:
        data = request.get_json()
        project = data.get("project")
        project_name = data.get("projectName")
        ust = data.get("ust")

        if not project or not ust:
            return jsonify({"error": "Invalid input"}), 400

        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

        ust_path = os.path.join(base_dir, "data", "output", f"{project}_single_ust.json")

        with open(ust_path, "w") as f:
            json.dump([ust], f, indent=2)

        testvault_script = os.path.join(base_dir, "api", "testvault_testcase_request.py")
        subprocess.run([sys.executable, testvault_script, project_name], check=True)

        testcase_file = os.path.join(base_dir, "data", "output", f"TESTVAULT_{project_name}.json")

        result_path = map_jira_to_testcases(ust_path, testcase_file)

        with open(result_path, "r") as f:
            results = json.load(f)

        mapped = results[0]["matched_testcases"] if results else []

        return jsonify({
            "status": "success",
            "mapped_testcases": mapped
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ================= RUN =================

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(debug=False, host='0.0.0.0', port=port)