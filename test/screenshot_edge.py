import argparse
import os
import time
import threading
import requests
import urllib3
import shutil
from concurrent.futures import ThreadPoolExecutor, as_completed
from selenium import webdriver
from selenium.webdriver.edge.service import Service
from selenium.webdriver.edge.options import Options
from selenium.common.exceptions import (
    TimeoutException, 
    UnexpectedAlertPresentException, 
    NoAlertPresentException,
    WebDriverException
)

# SSL 경고 무시
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def get_edge_driver():
    """인터넷 연결 없이 로컬 드라이버만 사용합니다."""
    try:
        basePath = os.getcwd()
        # Edge 드라이버 경로 (수동으로 넣어줘야 함)
        driver_path = os.path.join(basePath, 'installfiles', 'msedgedriver.exe')
        
        if not os.path.exists(driver_path):
            print(f"  [-] Error: {driver_path} not found! Please put msedgedriver.exe in installfiles folder.")
            return None

        service = Service(executable_path=driver_path)
        
        edge_options = Options()
        edge_options.add_argument("--headless=new") # 창 없는 모드
        edge_options.add_argument("--ignore-certificate-errors")
        edge_options.add_argument("--disable-web-security")
        edge_options.add_argument("--no-sandbox")
        edge_options.add_argument("--disable-dev-shm-usage")
        edge_options.add_argument("--window-size=1920,1080")
        # 자동화 탐지 방지
        edge_options.add_argument("--disable-blink-features=AutomationControlled")
        
        driver = webdriver.Edge(service=service, options=edge_options)
        driver.set_page_load_timeout(30)
        return driver
    except Exception as e:
        print(f"  [-] Failed to launch Edge: {e}")
        return None

def handle_alerts(driver):
    try:
        for _ in range(3):
            try:
                alert = driver.switch_to.alert
                alert.dismiss()
            except NoAlertPresentException:
                break
    except:
        pass

def screenshot_task(url, images_path):
    driver = None
    try:
        print(f"[*] Processing: {url}")
        
        driver = get_edge_driver()
        if not driver: return

        try:
            driver.get(url)
        except UnexpectedAlertPresentException:
            handle_alerts(driver)
        except TimeoutException:
            print(f"  [!] Timeout for {url}. Capturing current state...")
        except Exception as e:
            err_msg = str(e).upper()
            # 확실한 접속 불가 에러만 걸러냄
            ignore = ["ERR_UNSAFE_PORT", "ERR_CONNECTION_REFUSED", "ERR_NAME_NOT_RESOLVED", "ERR_ADDRESS_UNREACHABLE"]
            if any(code in err_msg for code in ignore):
                return

        # 페이지 로딩 대기 및 에러 페이지 검증
        time.sleep(3)
        try:
            source = driver.page_source.upper()
            if "ERR_CONNECTION" in source or "사이트에 연결할 수 없음" in driver.title:
                return
        except: pass

        # 파일명 생성 및 저장
        scheme = url.split('://')[0]
        safe_name = url.split('://')[-1].replace(':', '_').replace('/', '_').replace('?', '_')
        image_name = f"{safe_name}_{scheme}.png"
        screenshot_path = os.path.join(images_path, image_name)

        try:
            driver.save_screenshot(screenshot_path)
            print(f"  [+] Saved: {screenshot_path}")
        except UnexpectedAlertPresentException:
            handle_alerts(driver)
            driver.save_screenshot(screenshot_path)
            print(f"  [+] Saved (after alert): {screenshot_path}")

    except Exception as e:
        print(f"  [-] Task error for {url}: {e}")
    finally:
        if driver:
            try: driver.quit()
            except: pass

def main():
    parser = argparse.ArgumentParser(description="Offline Edge Screenshot Tool")
    parser.add_argument("-f", "--file", default="ipList.txt", help="Input file path")
    parser.add_argument("-t", "--threads", type=int, default=5, help="Thread count")
    args = parser.parse_args()

    images_path = os.path.join(os.getcwd(), 'images_edge')
    os.makedirs(images_path, exist_ok=True)
    
    if not os.path.exists(args.file):
        print(f"[-] {args.file} not found.")
        return

    targets = []
    with open(args.file, "r", encoding='utf-8') as f:
        for line in f:
            t = line.strip()
            if not t: continue
            if t.startswith("http"): targets.append(t)
            else:
                targets.append(f"http://{t}")
                targets.append(f"https://{t}")

    print(f"[*] Starting tasks with {args.threads} threads using Edge (Offline Mode)...")
    
    with ThreadPoolExecutor(max_workers=args.threads) as executor:
        futures = [executor.submit(screenshot_task, url, images_path) for url in targets]
        for future in as_completed(futures):
            try: future.result()
            except Exception as e: print(f"  [-] Thread error: {e}")

if __name__ == "__main__":
    main()
