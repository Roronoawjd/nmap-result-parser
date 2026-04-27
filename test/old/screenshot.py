from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.alert import Alert
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException, 
    UnexpectedAlertPresentException, 
    NoAlertPresentException,
    WebDriverException,
    NoSuchWindowException
)
from webdriver_manager.chrome import ChromeDriverManager
from requests.exceptions import RequestException

import time
import os
import requests
import urllib3
import shutil
import sys

# SSL 경고 무시
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def get_driver():
    """브라우저 실행 중 발생하는 에러도 포괄적으로 처리합니다."""
    try:
        basePath = os.getcwd()
        install_dir = os.path.join(basePath, 'installfiles')
        chromePath = os.path.join(install_dir, 'chromedriver.exe')
        os.makedirs(install_dir, exist_ok=True)

        if not os.path.exists(chromePath):
            print("[+] Downloading chromedriver...")
            downloaded_path = ChromeDriverManager().install()
            shutil.copy2(downloaded_path, chromePath)

        service = Service(executable_path=chromePath)
        
        chrome_options = Options()
        chrome_options.add_argument("--ignore-certificate-errors")
        chrome_options.add_argument("--ignore-ssl-errors")
        chrome_options.add_argument("--disable-web-security")
        chrome_options.add_argument("--headless=new")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--window-size=1920,1080")
        chrome_options.add_argument("--disable-blink-features=AutomationControlled")
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        
        driver = webdriver.Chrome(service=service, options=chrome_options)
        driver.set_page_load_timeout(30)
        return driver
    except Exception as e:
        print(f"  [-] Failed to launch browser: {e}")
        return None

def handle_alerts_silently(driver):
    try:
        for _ in range(5):
            try:
                alert = driver.switch_to.alert
                alert.dismiss()
            except NoAlertPresentException:
                break
    except:
        pass

def take_robust_screenshot(driver, screenshot_path):
    try:
        driver.save_screenshot(screenshot_path)
        return True
    except UnexpectedAlertPresentException:
        print("  [!] Found alert during screenshot. Dismissing and retrying...")
        handle_alerts_silently(driver)
        try:
            driver.save_screenshot(screenshot_path)
            return True
        except:
            return False
    except Exception as e:
        print(f"  [-] Screenshot command failed: {e}")
        return False

def screenshot(url, images_path):
    driver = None
    try:
        print(f"[*] Processing: {url}")
        driver = get_driver()
        if not driver:
            return None
        
        try:
            driver.get(url)
        except UnexpectedAlertPresentException:
            handle_alerts_silently(driver)
        except TimeoutException:
            print(f"  [!] Timeout for {url}. Capturing current state...")
        except Exception as e:
            err_msg = str(e).upper()
            # 제외할 브라우저 에러 목록 (대문자로 체크)
            ignore_errors = [
                "ERR_UNSAFE_PORT", 
                "ERR_EMPTY_RESPONSE", 
                "ERR_SSL_PROTOCOL_ERROR",
                "ERR_CONNECTION_REFUSED",
                "ERR_NAME_NOT_RESOLVED",
                "ERR_CONNECTION_TIMED_OUT",
                "ERR_CONNECTION_CLOSED",
                "ERR_CONNECTION_RESET",
                "ERR_ADDRESS_UNREACHABLE"
            ]
            
            if any(err in err_msg for err in ignore_errors):
                specific_err = next((err for err in ignore_errors if err in err_msg), "Connection Error")
                print(f"  [-] Skipping: {specific_err} for {url}")
                return None
            
            # 그 외의 내비게이션 에러가 발생한 경우, 스크린샷을 찍지 않고 종료
            print(f"  [-] Navigation failed ({err_msg[:50]}...). Skipping screenshot.")
            return None

        # 내비게이션은 성공했으나 크롬 자체 에러 페이지인 경우 (제목이나 소스 확인)
        try:
            page_title = driver.title
            page_source = driver.page_source.upper()
            if not page_title or "사이트에 연결할 수 없음" in page_title or "ERR_" in page_source:
                # 크롬 에러 페이지 특유의 문구가 보이면 건너뜀
                print(f"  [-] Chrome error page detected. Skipping: {url}")
                return None
        except:
            pass

        time.sleep(3)
        
        scheme = url.split('://')[0]
        safe_name = url.split('://')[-1].replace(':', '_').replace('/', '_').replace('?', '_').replace('&', '_')
        image_name = f"{safe_name}_{scheme}.png"
        screenshot_path = os.path.join(images_path, image_name)
        
        if take_robust_screenshot(driver, screenshot_path):
            print(f"  [+] Saved: {screenshot_path}")
            return screenshot_path
        
    except Exception as err:
        print(f"  [-] Non-fatal error in screenshot function: {err}")
    finally:
        if driver:
            try:
                driver.quit()
            except:
                pass
    return None

def main():
    base_path = os.getcwd()
    images_path = os.path.join(base_path, 'images')
    os.makedirs(images_path, exist_ok=True)
    
    list_file = "ipList.txt"
    if not os.path.exists(list_file):
        print(f"[-] {list_file} not found.")
        return

    try:
        with open(list_file, "r", encoding='utf-8') as f:
            targets = [line.strip() for line in f if line.strip()]
    except Exception as e:
        print(f"[-] Failed to read {list_file}: {e}")
        return

    for target in targets:
        # 각 타겟별로 다시 한번 try-except를 감싸서 전체 루프를 보호합니다.
        try:
            if target.startswith("http://") or target.startswith("https://"):
                urls = [target]
            else:
                urls = [f"http://{target}", f"https://{target}"]
            
            for url in urls:
                try:
                    screenshot(url, images_path)
                except Exception as inner_e:
                    print(f"  [-] Unexpected error for {url}: {inner_e}")
        except Exception as target_e:
            print(f"  [-] Failed to process target {target}: {target_e}")

    print("[*] All tasks finished.")

if __name__ == "__main__":
    main()
