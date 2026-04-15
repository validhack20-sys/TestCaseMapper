import json
import time
import os
from selenium import webdriver
from selenium.webdriver.edge.options import Options
from selenium.webdriver.edge.service import Service


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
COOKIES_FILE = os.path.join(SCRIPT_DIR, "..", "data", "output", "cookies.json")
WEBDRIVER_PATH = os.path.join(SCRIPT_DIR, "..", "Webdriver", "msedgedriver.exe")

TESTVAULT_URL = "https://testvault.dell.com/home"

def create_authenticated_session():
    options = Options()
    options.use_chromium = True
    options.add_argument("--start-maximized")

    service = Service(executable_path=WEBDRIVER_PATH)
    driver = webdriver.Edge(service=service, options=options)
    driver.get(TESTVAULT_URL)
    time.sleep(3)

    with open(COOKIES_FILE, "r") as f:
        cookies = json.load(f)
    for cookie in cookies:
        if "sameSite" in cookie:
            cookie.pop("samaSite")
        if "expiry" in cookie:
            cookie["expiry"] = int(cookie["expiry"])
        driver.add_cookie(cookie)

    print("cookies injected")
    driver.get(TESTVAULT_URL)
    time.sleep(3)
    return driver