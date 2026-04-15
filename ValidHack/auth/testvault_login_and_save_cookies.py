# import json
# import time
# import os
# from selenium import webdriver
# from selenium.webdriver.edge.service import Service
# from selenium.webdriver.edge.options import Options
# from selenium.webdriver.common.by import By
# from selenium.webdriver.support.ui import WebDriverWait
# from selenium.webdriver.support import expected_conditions as EC
# from selenium.webdriver.common.keys import Keys


# SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
# CONFIG_FILE = os.path.join(SCRIPT_DIR, "..", "data", "input", "user_config.json")
# COOKIES_FILE = os.path.join(SCRIPT_DIR, "..", "data", "output", "cookies.json")
# WEBDRIVER_PATH = os.path.join(SCRIPT_DIR, "..", "Webdriver", "msedgedriver.exe")

# TESTVAULT_URL = "https://testvault.dell.com"
# TARGET_URL = "https://testvault.dell.com/Home"


# # -------------------------------------------------
# # ✅ SKIP LOGIN IF COOKIES ALREADY EXIST
# # -------------------------------------------------
# if os.path.exists(COOKIES_FILE) and os.path.getsize(COOKIES_FILE) > 100:
#     print("✅ Cookies already exist. Skipping TestVault login.")
#     exit(0)


# # -------------------------------------------------
# # Load email
# # -------------------------------------------------
# with open(CONFIG_FILE) as f:
#     email = json.load(f).get("email")


# # -------------------------------------------------
# # Selenium Options (STABILITY FIX)
# # -------------------------------------------------
# options = Options()
# options.use_chromium = True
# options.add_argument("--window-size=1920,1080")

# # ✅ STABILITY FLAGS (CRITICAL)
# options.add_argument("--ignore-certificate-errors")
# options.add_argument("--ignore-ssl-errors=yes")
# options.add_argument("--disable-background-networking")
# options.add_argument("--disable-features=NetworkService")
# options.add_argument("--disable-dev-shm-usage")
# options.add_argument("--no-sandbox")
# options.add_argument("--log-level=3")


# service = Service(executable_path=WEBDRIVER_PATH)
# driver = webdriver.Edge(service=service, options=options)

# try:
#     print("🌐 Opening TestVault...")
#     driver.get(TESTVAULT_URL)

#     WebDriverWait(driver, 30).until(
#         EC.element_to_be_clickable((By.ID, "btn-login"))
#     ).click()

#     WebDriverWait(driver, 30).until(
#         EC.presence_of_element_located((By.ID, "SignInModel_EmailAddress"))
#     )

#     print("✍️ Entering email...")
#     field = driver.find_element(By.ID, "SignInModel_EmailAddress")
#     field.clear()
#     field.send_keys(email)
#     field.send_keys(Keys.TAB)
#     time.sleep(2)

#     print("➡️ Continuing SSO...")
#     sso_button = WebDriverWait(driver, 15).until(
#         EC.element_to_be_clickable((By.ID, "btnSSoContinue"))
#     )
#     driver.execute_script("arguments[0].click();", sso_button)

#     print("⏳ Waiting for TestVault home...")
#     WebDriverWait(driver, 120).until(EC.url_to_be(TARGET_URL))

#     # ✅ LET SESSION FULLY STABILIZE
#     time.sleep(10)

#     print("🍪 Saving cookies...")
#     cookies = [
#         c for c in driver.get_cookies()
#         if "testvault.dell.com" in c.get("domain", "")
#     ]

#     with open(COOKIES_FILE, "w") as f:
#         json.dump(cookies, f, indent=2)

#     print(f"✅ Cookies saved to {COOKIES_FILE}")

# except Exception as e:
#     print("❌ Login failed:", e)
#     driver.save_screenshot("testvault_login_error.png")

# finally:
#     # ✅ SMALL DELAY BEFORE QUIT (IMPORTANT)
#     time.sleep(3)
#     driver.quit()










# --------------------------------------
# import json
# import time
# import os
# import traceback
# from selenium import webdriver
# from selenium.webdriver.edge.service import Service
# from selenium.webdriver.edge.options import Options
# from selenium.webdriver.common.by import By
# from selenium.webdriver.support.ui import WebDriverWait
# from selenium.webdriver.support import expected_conditions as EC
# from selenium.webdriver.common.keys import Keys


# SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
# CONFIG_FILE = os.path.join(SCRIPT_DIR, "..", "data", "input", "user_config.json")
# COOKIES_FILE = os.path.join(SCRIPT_DIR, "..", "data", "output", "cookies.json")
# WEBDRIVER_PATH = os.path.join(SCRIPT_DIR, "..", "Webdriver", "msedgedriver.exe")

# TESTVAULT_URL = "https://testvault.dell.com"


# # -------------------------------------------------
# # ✅ ALWAYS LOGIN → DELETE OLD COOKIES
# # -------------------------------------------------
# if os.path.exists(COOKIES_FILE):
#     try:
#         os.remove(COOKIES_FILE)
#         print("🗑️ Old cookies deleted")
#     except Exception as e:
#         print("⚠️ Could not delete old cookies:", e)


# # -------------------------------------------------
# # Load email
# # -------------------------------------------------
# with open(CONFIG_FILE) as f:
#     email = json.load(f).get("email")


# # -------------------------------------------------
# # Selenium Options
# # -------------------------------------------------
# options = Options()
# options.use_chromium = True
# options.add_argument("--window-size=1920,1080")

# # Stability flags
# options.add_argument("--ignore-certificate-errors")
# options.add_argument("--ignore-ssl-errors=yes")
# options.add_argument("--disable-background-networking")
# options.add_argument("--disable-dev-shm-usage")
# options.add_argument("--no-sandbox")
# options.add_argument("--log-level=3")


# service = Service(executable_path=WEBDRIVER_PATH)
# driver = webdriver.Edge(service=service, options=options)

# try:
#     print("🌐 Opening TestVault...")
#     driver.get(TESTVAULT_URL)

#     # Click login
#     WebDriverWait(driver, 30).until(
#         EC.element_to_be_clickable((By.ID, "btn-login"))
#     ).click()

#     # Enter email
#     WebDriverWait(driver, 30).until(
#         EC.presence_of_element_located((By.ID, "SignInModel_EmailAddress"))
#     )

#     print("✍️ Entering email...")
#     field = driver.find_element(By.ID, "SignInModel_EmailAddress")
#     field.clear()
#     field.send_keys(email)
#     field.send_keys(Keys.TAB)
#     time.sleep(2)

#     # Continue SSO
#     print("➡️ Continuing SSO...")
#     sso_button = WebDriverWait(driver, 20).until(
#         EC.element_to_be_clickable((By.ID, "btnSSoContinue"))
#     )
#     driver.execute_script("arguments[0].click();", sso_button)

#     # -------------------------------------------------
#     # 🔥 HANDLE SSO / MFA MANUALLY (IMPORTANT)
#     # -------------------------------------------------
#     print("🔐 Please complete SSO login manually (if required)...")
#     print("⏳ Waiting for login to complete...")

#     WebDriverWait(driver, 300).until(
#         EC.url_contains("testvault.dell.com")
#     )

#     # Extra stabilization
#     time.sleep(10)

#     print("🍪 Collecting cookies...")
#     cookies = [
#         c for c in driver.get_cookies()
#         if "testvault.dell.com" in c.get("domain", "")
#     ]

#     with open(COOKIES_FILE, "w") as f:
#         json.dump(cookies, f, indent=2)

#     print(f"✅ Cookies saved successfully to {COOKIES_FILE}")

# except Exception as e:
#     print("❌ Login failed:")
#     traceback.print_exc()
#     driver.save_screenshot("testvault_login_error.png")

# finally:
#     time.sleep(5)
#     driver.quit()
























import json, time, os
from selenium import webdriver
from selenium.webdriver.edge.service import Service
from selenium.webdriver.edge.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys


# SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
# CONFIG_FILE = os.path.join(SCRIPT_DIR, "..", "data", "input", "user_config.json")
#
# print(os.path.abspath("Webdriver/msedgedriver.exe"))
# SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
# WEBDRIVER_PATH = os.path.join(SCRIPT_DIR, "..", "Webdriver", "msedgedriver.exe")
#
#
# #CONFIG_FILE = "data/input/user_config.json"
# COOKIES_FILE = "data/output/cookies.json"
# #WEBDRIVER_PATH = "Webdriver/msedgedriver.exe"

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(SCRIPT_DIR, "..", "data", "input", "user_config.json")
COOKIES_FILE = os.path.join(SCRIPT_DIR, "..", "data", "output", "cookies.json")
WEBDRIVER_PATH = os.path.join(SCRIPT_DIR, "..", "Webdriver", "msedgedriver.exe")


TESTVAULT_URL = "https://testvault.dell.com"
TARGET_URL = "https://testvault.dell.com/Home"

# Load email
with open(CONFIG_FILE) as f:
    email = json.load(f).get("email")

options = Options()
options.use_chromium = True
#options.add_argument("--headless=new")  # Optional: run silently
options.add_argument("--window-size=1920,1080")

service = Service(executable_path=WEBDRIVER_PATH)
driver = webdriver.Edge(service=service, options=options)

try:
    driver.get(TESTVAULT_URL)
    WebDriverWait(driver, 30).until(EC.element_to_be_clickable((By.ID, "btn-login"))).click()
    WebDriverWait(driver, 30).until(EC.presence_of_element_located((By.ID, "SignInModel_EmailAddress")))

    field = driver.find_element(By.ID, "SignInModel_EmailAddress")
    field.clear()
    field.send_keys(email)
    field.send_keys(Keys.TAB)
    time.sleep(2)

    # Click continue
    sso_button = WebDriverWait(driver, 15).until(EC.element_to_be_clickable((By.ID, "btnSSoContinue")))
    driver.execute_script("arguments[0].click();", sso_button)

    WebDriverWait(driver, 120).until(EC.url_to_be(TARGET_URL))
    time.sleep(3)

    cookies = [c for c in driver.get_cookies() if "testvault.dell.com" in c["domain"]]
    with open(COOKIES_FILE, "w") as f:
        json.dump(cookies, f, indent=2)

    print(f"Cookies saved to {COOKIES_FILE}")
except Exception as e:
    print("Error:", e)
    driver.save_screenshot("error_screenshot.png")
finally:
    driver.quit()