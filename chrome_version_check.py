import subprocess
import re
import requests
import sys


def get_chrome_version():
    """Windows에서 Chrome 버전 가져오기"""
    try:
        output = subprocess.check_output(
            r'reg query "HKEY_CURRENT_USER\Software\Google\Chrome\BLBeacon" /v version',
            shell=True
        ).decode()

        version = re.search(r"\d+\.\d+\.\d+\.\d+", output).group()
        return version
    except Exception:
        return None


def get_driver_old(chrome_version):
    """구버전 (114 이하) 방식"""
    try:
        major = chrome_version.split('.')[0]
        url = f"https://chromedriver.storage.googleapis.com/LATEST_RELEASE_{major}"
        res = requests.get(url)

        if res.status_code != 200 or "Error" in res.text:
            return None, None

        driver_version = res.text.strip()
        download_url = f"https://chromedriver.storage.googleapis.com/{driver_version}/chromedriver_win32.zip"
        return driver_version, download_url
    except Exception:
        return None, None


def get_driver_new(chrome_version):
    """신버전 (115 이상) 방식"""
    try:
        major = chrome_version.split('.')[0]
        url = "https://googlechromelabs.github.io/chrome-for-testing/known-good-versions-with-downloads.json"

        data = requests.get(url).json()

        for v in data["versions"]:
            if v["version"].startswith(major + "."):
                for d in v["downloads"]["chromedriver"]:
                    if d["platform"] == "win64":
                        return v["version"], d["url"]

        return None, None
    except Exception:
        return None, None


def main():
    chrome_version = get_chrome_version()

    if not chrome_version:
        print("[-] Chrome version not found")
        sys.exit(1)

    # chrome_version = "114.0.5735.90"  # 테스트용 OLD 버전, 실제로는 get_chrome_version()에서 가져온 버전을 사용해야 함
    # chrome_version = "147.0.7727.102"  # 테스트용 NEW 버전, 실제로는 get_chrome_version()에서 가져온 버전을 사용해야 함
    
    major = int(chrome_version.split('.')[0])

    print(f"[+] Chrome version: {chrome_version}")

    if major <= 114:
        driver_version, url = get_driver_old(chrome_version)
    else:
        driver_version, url = get_driver_new(chrome_version)

    if driver_version:
        print(f"[+] Matching ChromeDriver: {driver_version}")
        print(f"[+] Download URL:\n{url}")
    else:
        print("[-] Failed to find matching ChromeDriver")


if __name__ == "__main__":
    main()