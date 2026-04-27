import asyncio
import argparse
import os
import sys
from playwright.async_api import async_playwright

# 폐쇄망 환경을 위한 브라우저 경로 설정
current_dir = os.getcwd()
browser_bin_path = os.path.join(current_dir, 'pw-browsers')
os.environ["PLAYWRIGHT_BROWSERS_PATH"] = browser_bin_path

async def handle_dialog(dialog):
    """비동기적으로 알럿창을 처리합니다."""
    print(f"  [!] Alert detected: {dialog.message}")
    await dialog.dismiss()

async def take_screenshot(browser_context, url, images_path, semaphore):
    """서버 응답이 유효한 경우에만 스크린샷을 찍습니다."""
    async with semaphore:
        page = await browser_context.new_page()
        try:
            # 알럿창이 뜨면 에러 없이 비동기로 닫기
            page.on("dialog", lambda dialog: asyncio.create_task(handle_dialog(dialog)))

            try:
                # 페이지 이동
                response = await page.goto(url, timeout=20000, wait_until="domcontentloaded")
                
                # 1. 응답 객체가 없거나 상태 코드가 없으면 종료
                if not response or not response.status:
                    return

            except Exception as e:
                err_msg = str(e).upper()
                # 차단할 에러 목록 확장
                ignore_errors = [
                    "ERR_UNSAFE_PORT", "ERR_NAME_NOT_RESOLVED", "ERR_CONNECTION_REFUSED", 
                    "ERR_ADDRESS_UNREACHABLE", "ERR_CONNECTION_CLOSED", "ERR_EMPTY_RESPONSE",
                    "ERR_SSL_PROTOCOL_ERROR", "ERR_INVALID_HTTP_RESPONSE", "ERR_CONNECTION_RESET"
                ]
                if any(err in err_msg for err in ignore_errors):
                    return
                # 기타 알 수 없는 에러가 발생한 경우 촬영하지 않고 종료
                return

            # 로딩 대기
            await asyncio.sleep(2)

            # 2. 페이지 내용 및 제목 검증
            content = await page.content()
            # source_upper = content.upper()
            title = await page.title()
            # title_upper = title.upper()

            # # 브라우저 자체 에러 페이지 문구 체크
            # network_fail_indicators = [
            #     "사이트에 연결할 수 없음", "DNS_PROBE_FINISHED", "ERR_CONNECTION_", 
            #     "ERR_EMPTY_RESPONSE", "ERR_INVALID_HTTP_RESPONSE"
            # ]
            
            # # 제목이나 소스에 에러 지표가 있는 경우
            # if any(ind in title_upper or ind in source_upper for ind in network_fail_indicators):
            #     # 서버가 명시적으로 응답한 에러(4xx, 5xx)가 아니라면 브라우저 에러 페이지로 간주
            #     if response.status < 400:
            #         return
            #     # 상태 코드가 있더라도 제목이 비어있고 소스에 ERR_가 있으면 가짜 페이지임
            #     if not title and "ERR_" in source_upper:
            #         return

            # 파일명 생성
            scheme = url.split('://')[0]
            safe_name = url.split('://')[-1].replace(':', '_').replace('/', '_').replace('?', '_').replace('&', '_')
            image_name = f"{safe_name}_{scheme}.png"
            screenshot_path = os.path.join(images_path, image_name)

            # 스크린샷 저장
            await page.screenshot(path=screenshot_path)
            print(f"  [+] Saved: {screenshot_path}")

        except Exception:
            pass
        finally:
            await page.close()

async def main():
    parser = argparse.ArgumentParser(description="Offline Playwright Screenshot Tool")
    parser.add_argument("-f", "--file", default="ipList.txt", help="Input file path")
    parser.add_argument("-t", "--threads", type=int, default=10, help="Concurrency limit")
    args = parser.parse_args()

    if not os.path.exists(browser_bin_path):
        print(f"[-] Error: Browser binaries not found in {browser_bin_path}")
        return

    images_path = os.path.join(os.getcwd(), 'images_pw_offline')
    os.makedirs(images_path, exist_ok=True)

    if not os.path.exists(args.file):
        print(f"[-] {args.file} not found.")
        return

    targets = []
    with open(args.file, "r", encoding='utf-8') as f:
        for line in f:
            target = line.strip()
            if not target: continue
            if target.startswith("http"):
                targets.append(target)
            else:
                targets.append(f"http://{target}")
                targets.append(f"https://{target}")

    print(f"[*] Starting {len(targets)} tasks with {args.threads} concurrency...")
    
    semaphore = asyncio.Semaphore(args.threads)

    async with async_playwright() as p:
        browser = None
        try:
            # Chromium 실행
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                ignore_https_errors=True, 
                viewport={'width': 1920, 'height': 1080}
            )

            tasks = [take_screenshot(context, url, images_path, semaphore) for url in targets]
            # 모든 태스크가 완료될 때까지 대기
            await asyncio.gather(*tasks)

        except Exception as e:
            print(f"[-] Global error: {e}")
        finally:
            if browser:
                await browser.close()
    
    print("[*] All tasks finished.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[-] Stopped by user.")
    except Exception as e:
        print(f"[-] System error: {e}")
