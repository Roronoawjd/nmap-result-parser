## xml to csv 변환

```
python nmap_xml_to_csv.py -f <xml 파일 명> -csv <csv 결과 경로>
```

## nmap 결과 터미널에 ip:port 출력

```
python nmap_xml_to_csv.py -f <xml 파일 명> -p
```

## screenshot_chrome.py

```
python screenshot_chrome.py

or

python screenshot_chrome.py -f ipList.txt -t 10
```

## screenshot_playwright_offline.py

### playwright 설치

```
pip install playwright
```

### 브라우저 저장 경로를 현재 폴더로 지정

1. 윈도우

```
set PLAYWRIGHT_BROWSERS_PATH=pw-browsers
```

2. 리눅스

```
export PLAYWRIGHT_BROWSERS_PATH=./pw-browsers
```

### Chromium 다운로드

```
playwright install chromium
```
