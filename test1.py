import requests
from bs4 import BeautifulSoup
from datetime import datetime
import re
import json

BOT_TOKEN = "8672420313:AAH8UCjMLQVPTkxyRW-vne88Zj4gQ0PdWgU"
BOT_NAME = "@tina_1111_bot"
CHAT_ID = "8638051208"
STOCK_SYMBOL = "2330.TW" # Changed stock symbol to 2330.TW
YAHOO_URL = f"https://tw.stock.yahoo.com/quote/{STOCK_SYMBOL}"

def get_yahoo_stock_price(url):
    headers = {
        "User-Agent": "Mozilla/5.0"
    }
    r = requests.get(url, headers=headers, timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")

    price = None

    # Attempt 1: Directly extract from fin-streamer's 'value' attribute using regex
    # Based on observation in the last error output:
    # <fin-streamer active="" class="..." data-field="regularMarketPrice" data-trend="none" value="230.50">230.50</fin-streamer>
    match_fin_streamer_value = re.search(r'<fin-streamer[^>]*data-field="regularMarketPrice"[^>]*value="([\d.]+)"', r.text)
    if match_fin_streamer_value:
        try:
            price_str = match_fin_streamer_value.group(1)
            price = float(price_str)
            if price > 0:
                print(f"DEBUG: Price found via fin-streamer value regex: {price}")
        except ValueError:
            pass

    if price is None:
        # Attempt 2: More flexible regex for "regularMarketPrice" within the entire HTML text
        # Catches patterns like "regularMarketPrice": 230.50 or "regularMarketPrice": {"raw": 230.50}
        price_regex_flexible_in_html = re.search(
            r'"regularMarketPrice"\s*:\s*(?:\{[^}]*"raw"\s*:\s*|)(\d+\.?\d*)',
            r.text
        )
        if price_regex_flexible_in_html:
            try:
                price = float(price_regex_flexible_in_html.group(1))
                if price > 0:
                    print(f"DEBUG: Price found via flexible regularMarketPrice regex in HTML: {price}")
            except ValueError:
                pass

    if price is None:
        # Attempt 3: Direct CSS Selectors (kept as a fallback)
        selectors = [
            'fin-streamer[data-field="regularMarketPrice"]',
            'div[data-test="quote-header-info"] span[data-field="regularMarketPrice"]',
            'div[class*="D(ib) Mend(-16px)"] > fin-streamer'
        ]
        for sel in selectors:
            tag = soup.select_one(sel)
            if tag and tag.get_text(strip=True):
                txt = tag.get_text(strip=True).replace(",", "").strip()
                try:
                    price = float(txt)
                    if price > 0:
                        print(f"DEBUG: Price found via CSS selector: {price}")
                        break
                except ValueError:
                    pass

    if price is None:
        # Attempt 4: General script tag search (using the flexible regex pattern)
        script_tags = soup.find_all('script')
        for script in script_tags:
            script_content = script.string
            if script_content:
                price_match_in_script = re.search(
                    r'"regularMarketPrice"\s*:\s*(?:\{[^}]*"raw"\s*:\s*|)(\d+\.?\d*)',
                    script_content
                )
                if price_match_in_script:
                    try:
                        price = float(price_match_in_script.group(1))
                        if price > 0:
                            print(f"DEBUG: Price found via flexible regularMarketPrice regex in script tag: {price}")
                            break
                    except ValueError:
                        pass
            if price is not None: # If price found in this script, exit loop
                break

    if price is None:
        # Attempt 5: Very broad regex search for a number near "price" or "value" as a last resort
        broad_price_match = re.search(r'(?:price|value)"\s*:\s*(\d+\.?\d*)', r.text)
        if broad_price_match:
            try:
                price = float(broad_price_match.group(1))
                if price > 0:
                    print(f"DEBUG: Price found via broad regex in HTML: {price}")
            except ValueError:
                pass

    if price is None:
        print("DEBUG: Could not find price. HTML content for inspection:")
        print(soup.prettify()) # This will print the full parsed HTML
        raise ValueError("無法解析 Yahoo 股價，可能頁面結構已更新")

    return price

def send_telegram_message(message):
    api_url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "Markdown"
    }
    resp = requests.post(api_url, data=payload, timeout=20)
    resp.raise_for_status()
    return resp.json()

def main():
    try:
        price = get_yahoo_stock_price(YAHOO_URL)
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        message = (
            f"📈 *{STOCK_SYMBOL} 即時股價通知*\n"
            f"時間：{now}\n"
            f"股票：{STOCK_SYMBOL}\n"
            f"來源：Yahoo 股市\n"
            f"價格：{price}"
        )
        result = send_telegram_message(message)
        return result
    except ValueError as e:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        error_message = f"❌ *{STOCK_SYMBOL} 股價抓取失敗通知*\n時間：{now}\n錯誤：{e}"
        send_telegram_message(error_message)
        raise
    except requests.exceptions.HTTPError as e:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"Failed to send Telegram message. Time: {now}. Error: {e}")
        print("Please verify your BOT_TOKEN and CHAT_ID.")
        raise
    except Exception as e:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"An unexpected error occurred. Time: {now}. Error: {e}")
        raise

result = main()
result
