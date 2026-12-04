"""Automated screenshot capture script for Raahi project report."""

import time
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager

OUT_DIR = Path("report_assets")
OUT_DIR.mkdir(exist_ok=True)

chrome_options = Options()
chrome_options.add_argument("--headless=new")
chrome_options.add_argument("--window-size=1400,900")
chrome_options.add_argument("--disable-gpu")
chrome_options.add_argument("--no-sandbox")

driver = webdriver.Chrome(
    service=Service(ChromeDriverManager().install()),
    options=chrome_options
)

try:
    print("Loading Raahi Web UI...")
    driver.get("http://127.0.0.1:8000/")
    time.sleep(3)

    # 1. Main Overview Screenshot (Agra Cantt -> Taj East Gate default)
    driver.save_screenshot(str(OUT_DIR / "1_overview.png"))
    print("Captured: 1_overview.png")

    # 2. Open Proof Statistics Modal
    try:
        proof_btn = driver.find_element(By.XPATH, "//button[contains(., 'View Ride Impact Proof')]")
        proof_btn.click()
        time.sleep(1.5)
        driver.save_screenshot(str(OUT_DIR / "2_proof_statistics_modal.png"))
        print("Captured: 2_proof_statistics_modal.png")
        
        # Close modal
        close_btn = driver.find_element(By.XPATH, "//button[contains(., 'Close & Return to Map')]")
        close_btn.click()
        time.sleep(1)
    except Exception as e:
        print("Could not capture proof modal via desktop button:", e)

    # 3. Switch to Balanced Route (alpha = 1.2)
    try:
        balanced_btn = driver.find_element(By.XPATH, "//button[contains(., 'Balanced')]")
        balanced_btn.click()
        time.sleep(2)
        driver.save_screenshot(str(OUT_DIR / "3_route_balanced.png"))
        print("Captured: 3_route_balanced.png")
    except Exception as e:
        print("Could not switch to Balanced:", e)

    # 4. Switch to Fastest Route reference (alpha = 0.0)
    try:
        fastest_btn = driver.find_element(By.XPATH, "//button[contains(., 'Fastest')]")
        fastest_btn.click()
        time.sleep(2)
        driver.save_screenshot(str(OUT_DIR / "4_route_fastest.png"))
        print("Captured: 4_route_fastest.png")
    except Exception as e:
        print("Could not switch to Fastest:", e)

    # 5. Switch to Gentle Route (alpha = 3.5)
    try:
        gentle_btn = driver.find_element(By.XPATH, "//button[contains(., 'Gentle')]")
        gentle_btn.click()
        time.sleep(2)
        driver.save_screenshot(str(OUT_DIR / "5_route_gentle.png"))
        print("Captured: 5_route_gentle.png")
    except Exception as e:
        print("Could not switch to Gentle:", e)

    # 6. Interactive Checkpoint / Citizen Pothole Report Mode
    try:
        report_btn = driver.find_element(By.XPATH, "//button[contains(., 'Report Pothole')]")
        report_btn.click()
        time.sleep(1)
        driver.save_screenshot(str(OUT_DIR / "6_report_checkpoint_mode.png"))
        print("Captured: 6_report_checkpoint_mode.png")
        report_btn.click() # toggle off
    except Exception as e:
        print("Could not toggle report mode:", e)

    # 7. Mobile Viewport Simulation
    driver.set_window_size(430, 932) # iPhone 15 Pro Max size
    driver.get("http://127.0.0.1:8000/")
    time.sleep(2)
    driver.save_screenshot(str(OUT_DIR / "7_mobile_view.png"))
    print("Captured: 7_mobile_view.png")

finally:
    driver.quit()
    print("Finished capturing all real application screenshots.")
