import asyncio
import argparse
import os
import threading
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError

async def take_screenshot(browser_context, url, images_path, semaphore):
    """비동기 방식으로 스크린샷을 찍습니다."""
    async with semaphore: # 동시 실행 개수 제한
        page = await browser_context.new_page()
        try:
            print(f"[*] Processing: {url}")
            
            # 알럿/팝업 자동 닫기 설정
            page.on("dialog", lambda dialog: dialog.dismiss())

            # 페이지 이동
            try:
                response = await page.goto(url, timeout=30000, wait_until="domcontentloaded")
            except Exception as e:
                err_msg = str(e).upper()
                # 불필요한 에러 필터링
                ignore_errors = ["ERR_UNSAFE_PORT", "ERR_EMPTY_RESPONSE", "ERR_SSL_PROTOCOL_ERROR", 
                                 "ERR_CONNECTION_REFUSED", "ERR_NAME_NOT_RESOLVED", "ERR_CONNECTION_CLOSED"]
                if any(err in err_msg for err in ignore_errors):
                    return
                # 타임아웃 등의 에러가 나도 일단 찍어봄
                print(f"  [!] Navigation warning for {url}: {err_msg[:50]}")

            # 로딩 대기
            await asyncio.sleep(2)

            # 크롬 에러 페이지 스타일 감지 (Playwright의 Webkit 기준 에러 페이지 제외)
            title = await page.title()
            if not title or "ERROR" in title.upper() or "사이트에 연결할 수 없음" in title:
                return

            # 파일명 생성
            scheme = url.split('://')[0]
            safe_name = url.split('://')[-1].replace(':', '_').replace('/', '_').replace('?', '_').replace('&', '_')
            image_name = f"{safe_name}_{scheme}.png"
            screenshot_path = os.path.join(images_path, image_name)

            # 스크린샷 저장
            await page.screenshot(path=screenshot_path, full_page=False)
            print(f"  [+] Saved: {screenshot_path}")

        except Exception as e:
            print(f"  [-] Task error for {url}: {e}")
        finally:
            await page.close()

async def main():
    parser = argparse.ArgumentParser(description="Non-Chrome Multi-threaded Screenshot Tool (Playwright)")
    parser.add_argument("-f", "--file", default="ipList.txt", help="Input file path")
    parser.add_argument("-t", "--threads", type=int, default=10, help="Concurrency limit")
    args = parser.parse_args()

    if not os.path.exists(args.file):
        print(f"[-] {args.file} not found.")
        return

    images_path = os.path.join(os.getcwd(), 'images_pw')
    os.makedirs(images_path, exist_ok=True)

    targets = []
    with open(args.file, "r", encoding='utf-8') as f:
        for line in f:
            target = line.strip()
            if not target: continue
            if target.startswith("http://") or target.startswith("https://"):
                targets.append(target)
            else:
                targets.append(f"http://{target}")
                targets.append(f"https://{target}")

    # 동시 실행 제한 세마포어 (쓰레드 대신 비동기 세마포어 사용)
    semaphore = asyncio.Semaphore(args.threads)

    async with async_playwright() as p:
        # Webkit (Safari 엔진) 사용 - 크롬과 완전 무관
        browser = await p.webkit.launch(headless=True)
        # 컨텍스트 생성 (SSL 무시 설정 포함)
        context = await browser.new_context(ignore_https_errors=True, viewport={'width': 1920, 'height': 1080})

        tasks = [take_screenshot(context, url, images_path, semaphore) for url in targets]
        await asyncio.gather(*tasks)

        await browser.close()
    
    print("[*] All tasks completed.")

if __name__ == "__main__":
    asyncio.run(main())
