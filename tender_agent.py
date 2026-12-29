import json
import os
import requests
from bs4 import BeautifulSoup

# --- १. तपाईंको फिल्टर सेटिङ्स ---
# कुन-कुन जिल्लाको टेन्डर चाहिएको?
TARGET_DISTRICTS = ["morang", "biratnagar", "sunsari", "jhapa", "dhankuta", "ilam"]

# कुन-कुन सामान/क्षेत्रको टेन्डर चाहिएको? (खाली [] छोडेमा जिल्लाका सबै आउँछन्)
TARGET_KEYWORDS = [
    "stationery", "printing", "computer", "laptop", "printer", "it ",
    "machinery", "equipment", "survey", "measuring", "instrument", "tools",
    "furniture", "supply", "goods"
]

# Telegram सेटिङ्स (Environment Variable बाट वा सिधै यहाँ राख्न सकिन्छ)
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "YOUR_CHAT_ID_HERE")

# पठाइसकेका टेन्डर सुरक्षित राख्ने फाइल
SEEN_FILE = "seen_tenders.json"

# लक्ष्यित URL (तपाईंले हेर्ने e-GP / सार्वजनिक सूचना पेजको लिङ्क यहाँ राख्नुहोस्)
TARGET_URL = "https://bolpatra.gov.np/egp/searchOpportunity"


def load_seen():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()


def save_seen(seen_set):
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(list(seen_set), f, ensure_ascii=False, indent=2)


def send_telegram(message):
    if TELEGRAM_BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        print("Telegram Token राखिएको छैन। कन्सोल आउटपुट:\n", message)
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    try:
        r = requests.post(url, json=payload, timeout=15)
        r.raise_for_status()
    except Exception as e:
        print(f"Telegram पठाउन समस्या: {e}")


def matches_filter(text):
    text_lower = text.lower()
    district_match = (
        any(d in text_lower for d in TARGET_DISTRICTS) if TARGET_DISTRICTS else True
    )
    keyword_match = (
        any(k in text_lower for k in TARGET_KEYWORDS) if TARGET_KEYWORDS else True
    )
    return district_match and keyword_match


def fetch_tenders():
    """
    नोट: सरकारी पोर्टलको HTML टेबलको संरचना/क्लास फरक पर्न सक्छ।
    अहिले यसले सामान्य HTML <table> का row हरू पढ्ने ढाँचा दिएको छ।
    """
    headers = {"User-Agent": "Mozilla/5.0"}
    resp = requests.get(TARGET_URL, headers=headers, timeout=30)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    tenders = []

    for row in soup.select("table tbody tr"):
        cols = [c.get_text(" ", strip=True) for c in row.find_all("td")]
        if len(cols) < 4:
            continue

        # कलमको क्रम पोर्टल अनुसार तलमाथि हुन सक्छ (उदाहरण ढाँचा):
        ifb_no = cols[0]
        title = cols[1]
        entity = cols[2]
        deadline = cols[3]
        link_tag = row.find("a", href=True)
        link = link_tag["href"] if link_tag else TARGET_URL

        tenders.append({
            "id": ifb_no,
            "title": title,
            "entity": entity,
            "deadline": deadline,
            "link": link,
        })
    return tenders


def main():
    seen = load_seen()
    try:
        tenders = fetch_tenders()
    except Exception as e:
        print(f"डाटा तान्न सकिएन: {e}")
        return

    new_matches = 0
    for t in tenders:
        tid = t["id"]
        if tid in seen:
            continue

        combined_text = f"{t['title']} {t['entity']}"
        if matches_filter(combined_text):
            msg = (
                f"<b>नयाँ टेन्डर सूचना!</b>\n"
                f"<b>IFB:</b> {t['id']}\n"
                f"<b>शीर्षक:</b> {t['title']}\n"
                f"<b>कार्यालय:</b> {t['entity']}\n"
                f"<b>अन्तिम मिति:</b> {t['deadline']}\n"
                f"<b>लिङ्क:</b> {t['link']}"
            )
            send_telegram(msg)
            new_matches += 1

        seen.add(tid)

    save_seen(seen)
    print(f"चेक सकियो। नयाँ मिलेको टेन्डर संख्या: {new_matches}")


if __name__ == "__main__":
    main()
