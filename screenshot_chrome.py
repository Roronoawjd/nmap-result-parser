import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import (
    TimeoutException, 
    UnexpectedAlertPresentException, 
    NoAlertPresentException,
    WebDriverException
)
from webdriver_manager.chrome import ChromeDriverManager
import time
import os
import requests
import urllib3
import shutil
import threading

# SSL 경고 무시
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# 드라이버 다운로드 시 쓰레드 충돌 방지를 위한 락
driver_lock = threading.Lock()

def get_driver():
    """각 쓰레드에서 개별적으로 브라우저를 실행합니다."""
    try:
        basePath = os.getcwd()
        install_dir = os.path.join(basePath, 'installfiles')
        chromePath = os.path.join(install_dir, 'chromedriver.exe')
        
        with driver_lock: # 다운로드 및 파일 복사는 한 번에 한 쓰레드만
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
        print(f"  [-] Driver creation error: {e}")
        return None

def handle_alerts_silently(driver):
    try:
        for _ in range(3):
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
        handle_alerts_silently(driver)
        try:
            driver.save_screenshot(screenshot_path)
            return True
        except:
            return False
    except Exception as e:
        print(f"  [-] Screenshot failed: {e}")
        return False

def screenshot_task(url, images_path):
    """실제 촬영을 수행하는 단위 작업입니다."""
    driver = None
    try:
        print(f"[*] Processing: {url}")
        
        # 1차 웹 서버 생존 확인 (선택 사항이나 속도를 위해 권장)
        # 만약 웹 서버가 응답을 안하면 브라우저를 띄우지 않고 종료하여 리소스 절약
        try:
            requests.get(url, timeout=3, verify=False)
        except Exception:
            # 타임아웃 등으로 죽어있으면 패스 (하지만 브라우저가 더 잘 잡을 수도 있으므로 일단 진행)
            pass

        driver = get_driver()
        if not driver:
            # 드라이버 생성 실패 시 한 번 더 재시도
            time.sleep(1)
            driver = get_driver()
            if not driver: return

        try:
            driver.get(url)
        except UnexpectedAlertPresentException:
            handle_alerts_silently(driver)
        except TimeoutException:
            print(f"  [!] Timeout for {url}. Attempting capture...")
        except Exception as e:
            err_msg = str(e).upper()
            ignore_errors = ["ERR_UNSAFE_PORT", "ERR_EMPTY_RESPONSE", "ERR_SSL_PROTOCOL_ERROR", 
                             "ERR_CONNECTION_REFUSED", "ERR_NAME_NOT_RESOLVED", "ERR_CONNECTION_CLOSED"]
            if any(err in err_msg for err in ignore_errors):
                return
            # 그 외 에러는 일단 찍어봄 (웹 서버가 살아있을 가능성 대비)

        # 크롬 에러 페이지 검증 (강화)
        try:
            source_upper = driver.page_source.upper()
            title_upper = driver.title.upper()
            
            # 1. 명시적인 에러 코드 확인 (ERR_UNSAFE_PORT, ERR_CONNECTION_REFUSED 등)
            ignore_codes = [
                "ERR_UNSAFE_PORT", "ERR_EMPTY_RESPONSE", "ERR_SSL_PROTOCOL_ERROR", 
                "ERR_CONNECTION_REFUSED", "ERR_NAME_NOT_RESOLVED", "ERR_CONNECTION_CLOSED",
                "ERR_CONNECTION_RESET", "ERR_ADDRESS_UNREACHABLE", "ERR_CONNECTION_TIMED_OUT"
            ]
            
            if any(code in source_upper for code in ignore_codes):
                # 소스 코드 내에 위 에러 코드가 하나라도 있으면 촬영 안 함
                return

            # # 2. 제목이나 내용이 브라우저 에러 페이지인 경우 (한국어/영어 대응)
            # error_indicators = [
            #     "사이트에 연결할 수 없음", "CAN'T REACH THIS PAGE", 
            #     "CONNECTION_ERROR", "NETERROR", "DNS_PROBE_FINISHED"
            # ]
            # if not driver.title or any(ind in title_upper or ind in source_upper for ind in error_indicators):
            #     return
                
        except Exception:
            pass

        time.sleep(2) # 렌더링 대기
        
        scheme = url.split('://')[0]
        safe_name = url.split('://')[-1].replace(':', '_').replace('/', '_').replace('?', '_').replace('&', '_')
        image_name = f"{safe_name}_{scheme}.png"
        screenshot_path = os.path.join(images_path, image_name)
        
        if take_robust_screenshot(driver, screenshot_path):
            print(f"  [+] Saved: {screenshot_path}")
            
    except Exception as e:
        print(f"  [-] Task error for {url}: {e}")
    finally:
        if driver:
            try: driver.quit()
            except: pass

def main():
    parser = argparse.ArgumentParser(description="Multi-threaded Web Screenshot Tool")
    parser.add_argument("-f", "--file", default="ipList.txt", help="Input file path (default: ipList.txt)")
    parser.add_argument("-t", "--threads", type=int, default=5, help="Number of concurrent threads (default: 5)")
    args = parser.parse_args()

    base_path = os.getcwd()
    images_path = os.path.join(base_path, 'images')
    os.makedirs(images_path, exist_ok=True)
    
    if not os.path.exists(args.file):
        print(f"[-] Error: {args.file} not found.")
        return

    targets = []
    try:
        with open(args.file, "r", encoding='utf-8') as f:
            for line in f:
                target = line.strip()
                if not target: continue
                if target.startswith("http://") or target.startswith("https://"):
                    targets.append(target)
                else:
                    targets.append(f"http://{target}")
                    targets.append(f"https://{target}")
    except Exception as e:
        print(f"[-] Failed to read file: {e}")
        return

    print(f"[*] Starting screenshot tasks with {args.threads} threads...")
    
    with ThreadPoolExecutor(max_workers=args.threads) as executor:
        futures = [executor.submit(screenshot_task, url, images_path) for url in targets]
        for future in as_completed(futures):
            try:
                future.result() # 에러 발생 시 확인용
            except Exception as e:
                print(f"  [-] Thread execution error: {e}")

    print("[*] All tasks completed.")

if __name__ == "__main__":
    main()
