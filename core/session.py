"""Session management for automation."""
import pickle, time, os
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import config.settings as cfg

COOKIE_PATH = "data/cookies.pkl"

def save_login(driver):
    driver.get("https://www.naukri.com/nlogin/login")
    print("👉 Auto-logging in...")

    try:
        # Wait for email field
        email_field = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "input[placeholder*='Email']"))
        )
        email_field.send_keys(cfg.EMAIL)

        # Wait for password field
        password_field = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='password']"))
        )
        password_field.send_keys(cfg.PASSWORD)

        # Click login button
        login_btn = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, "button[type='submit']"))
        )
        login_btn.click()

        # Wait for login to complete (check for dashboard or profile)
        WebDriverWait(driver, 30).until(
            lambda d: "naukri.com" in d.current_url and "login" not in d.current_url
        )

        os.makedirs("data", exist_ok=True)
        pickle.dump(driver.get_cookies(), open(COOKIE_PATH, "wb"))
        print("✅ Cookies saved!")
        return True

    except Exception as e:
        print(f"❌ Auto-login failed: {e}")
        return False

def load_cookies(driver):
    driver.get("https://www.naukri.com")
    try:
        cookies = pickle.load(open(COOKIE_PATH, "rb"))
        for c in cookies:
            driver.add_cookie(c)
        driver.refresh()
        time.sleep(5)
        print("✅ Logged in via cookies")
        return True
    except Exception as e:
        print("❌ Cookie load failed:", e)
        return False