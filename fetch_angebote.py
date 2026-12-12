#!/usr/bin/env python3
"""
Automatisierter Flugblatt-Daten-Fetcher für 'richie spart' (Österreich)
Unterstützt BILLA, LIDL, PENNY (per urllib) sowie HOFER (optional per Playwright).
"""

import html as html_lib
import json
import re
from datetime import datetime
from urllib.request import Request, urlopen

OUTPUT_FILE = "angebote.json"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/json"
}

CATEGORY_RULES = {
    "Obst": ["apfel", "äpfel", "banane", "clementine", "mandarine", "birne", "erdbeere", "himbeere", "marille", "zwetschke", "kirsche", "traube", "orange", "zitrone", "kiwi", "avocado", "melone", "granatapfel", "mango", "ananas"],
    "Gemüse": ["tomate", "erdäpfel", "kartoffel", "karotte", "paprika", "zwiebel", "chinakohl", "salat", "gurke", "brokkoli", "zucchini", "melanzani", "champignon", "lauch", "knoblauch", "sellerie", "kohlrabi", "karfiol", "kraut", "fisolen", "kürbis", "spargel", "radieschen", "spinat", "rucola", "rettich", "rübe"],
    "Wurst": ["wurst", "extrawurst", "frankfurter", "salami", "käsekrainer", "schinken", "neuburger", "leberkäse", "kantwurst", "braunschweiger", "krakauer", "knacker", "speck", "streichwurst", "geselcht", "aufschnitt"],
    "Käse & Milchprodukte": ["käse", "bergkäse", "emmentaler", "gouda", "edamer", "mozzarella", "camembert", "frischkäse", "milch", "vollmilch", "butter", "teebutter", "schlagobers", "sauerrahm", "topfen", "joghurt", "bergbaron", "sahne", "quark", "feta", "parmesan"],
    "Fleisch": ["fleisch", "hühner", "faschiertes", "schopf", "rind", "schwein", "pute", "schnitzel", "kotelett", "filet", "braten", "ente", "gans"],
    "Pasta": ["pasta", "nudel", "spaghetti", "penne", "fusilli", "maccheroni", "tagliatelle", "lasagne", "rigatoni", "hörnchen", "spiralen", "barilla", "recheis"],
    "Tiefkühlprodukte": ["pizza", "fischstäbchen", "pommes", "tiefkühl", "eis", "cremespinat", "iglo", "dorsch", "lachs", "tk "],
    "Tier Nahrung": ["katzenfutter", "hundefutter", "whiskas", "purina", "pedigree", "dreamies", "cesar", "katze", "hund"],
    "Waschmittel": ["waschmittel", "persil", "ariel", "lenor", "weichspüler", "fewa", "tandil"],
    "Kosmetika": ["nivea", "duschgel", "shampoo", "zahnpasta", "deo", "creme", "seife", "lotion"],
    "Kaffee & Getränke": ["kaffee", "espresso", "dallmayr", "jacobs", "tchibo", "meinl", "lavazza", "saft", "limo", "wasser", "bier", "wein"],
    "Konserven": ["thunfisch", "mais", "polpa", "dose", "bohnen", "erbsen", "linsen", "kichererbsen", "suppe"]
}


def detect_category(title: str) -> str:
    lower = title.lower()
    for category, keywords in CATEGORY_RULES.items():
        if any(kw in lower for kw in keywords):
            return category
    return "Aktionen"


def generate_tags(title: str, brand: str, category: str) -> list:
    words = re.findall(r"[A-Za-zÄÖÜäöüß]{4,}", f"{title} {brand}")
    stopwords = {"stück", "packung", "becher", "flasche", "dose", "gramm", "liter", "oder", "ohne", "extra", "frisch", "feine"}
    tags = [category]
    for w in words:
        cap = w.capitalize()
        if w.lower() not in stopwords and cap not in tags:
            tags.append(cap)
        if len(tags) >= 6:
            break
    return tags


def fetch_billa(start_id: int) -> list:
    items = []
    url = "https://shop.billa.at/api/product-discovery/products?filter=promotion&pageSize=200"
    try:
        raw = json.loads(urlopen(Request(url, headers=HEADERS), timeout=15).read().decode("utf-8"))
        for idx, entry in enumerate(raw.get("results", [])):
            if not entry.get("inPromotion"):
                continue
            name = entry.get("name")
            price_obj = entry.get("price") or {}
            reg = price_obj.get("regular") or {}
            std = price_obj.get("standard") or {}
            cents = reg.get("value") or std.get("value")
            if not name or not cents:
                continue

            price_val = round(float(cents) / 100.0, 2)
            crossed = price_obj.get("crossed") or std.get("value")
            old_val = round(float(crossed) / 100.0, 2) if crossed and float(crossed) > float(cents) else round(price_val * 1.3, 2)

            brand_obj = entry.get("brand")
            brand = brand_obj.get("name") if isinstance(brand_obj, dict) else (brand_obj or "BILLA")
            unit = entry.get("volumeLabelShort") or entry.get("packageLabel") or "Packung"
            category = detect_category(name)

            items.append({
                "id": start_id + len(items),
                "name": str(name).strip(),
                "brand": str(brand).strip(),
                "category": category,
                "store": "BILLA",
                "price": price_val,
                "oldPrice": old_val,
                "unit": str(unit).strip(),
                "flyerPage": (idx % 20) + 1,
                "tags": generate_tags(name, brand, category)
            })
    except Exception as exc:
        print(f"[Hinweis] BILLA Fehler: {exc}")
    return items


def fetch_lidl(start_id: int) -> list:
    items = []
    url = "https://www.lidl.at/p/api/gridboxes/AT/de?max=200"
    try:
        raw = json.loads(urlopen(Request(url, headers=HEADERS), timeout=15).read().decode("utf-8"))
        if not isinstance(raw, list):
            return items
        for idx, entry in enumerate(raw):
            name = entry.get("fullTitle") or entry.get("title")
            price_obj = entry.get("price") or {}
            price_num = price_obj.get("price")
            if not name or not price_num:
                continue

            price_val = round(float(price_num), 2)
            old_num = price_obj.get("oldPrice")
            old_val = round(float(old_num), 2) if old_num and float(old_num) > price_val else round(price_val * 1.4, 2)

            brand_obj = entry.get("brand")
            brand = brand_obj.get("name") if isinstance(brand_obj, dict) else (brand_obj or "LIDL")
            pkg = price_obj.get("packaging") or {}
            unit = pkg.get("text") if isinstance(pkg, dict) else "Packung"
            category = detect_category(name)

            items.append({
                "id": start_id + len(items),
                "name": str(name).strip(),
                "brand": str(brand).strip(),
                "category": category,
                "store": "LIDL",
                "price": price_val,
                "oldPrice": old_val,
                "unit": str(unit or "Packung").strip(),
                "flyerPage": (idx % 16) + 1,
                "tags": generate_tags(name, brand, category)
            })
    except Exception as exc:
        print(f"[Hinweis] LIDL Fehler: {exc}")
    return items


def fetch_penny(start_id: int) -> list:
    items = []
    url = "https://www.penny.at/angebote"
    try:
        raw_html = urlopen(Request(url, headers=HEADERS), timeout=15).read().decode("utf-8", errors="ignore")
        tiles = re.findall(r'data-test="product-tile"[^>]*>.*?(?=data-test="product-tile"|$)', raw_html, re.S)
        for idx, tile in enumerate(tiles):
            slug_match = re.search(r'data-teaser-name="([^"]+)"', tile)
            raw_name = html_lib.unescape(slug_match.group(1)).strip().rstrip("*") if slug_match else ""
            texts = [
                re.sub(r"\s+", " ", html_lib.unescape(t)).strip()
                for t in re.findall(r">([^<]+)<", tile)
                if re.sub(r"\s+", " ", html_lib.unescape(t)).strip()
            ]
            if not raw_name and texts:
                raw_name = texts[0].rstrip("*")
            if not raw_name:
                continue

            found_prices = []
            for txt in texts:
                m = re.match(r"^(\d{1,3},\d{2})\s*€$", txt)
                if m:
                    found_prices.append(round(float(m.group(1).replace(",", ".")), 2))
            if not found_prices:
                continue

            price_val = found_prices[0]
            old_val = max(found_prices[1:]) if len(found_prices) > 1 and max(found_prices[1:]) > price_val else round(price_val * 1.4, 2)

            brand = "PENNY"
            for txt in texts[1:4]:
                if "•" in txt:
                    brand = txt.split("•", 1)[1].strip() or "PENNY"
                    break

            unit = "Packung"
            for txt in texts[1:5]:
                if re.search(r"\b(g|kg|ml|l|liter|stück|packung|becher|dose|flasche)\b", txt, re.I) and "€" not in txt and "gültig" not in txt.lower():
                    unit = txt
                    break

            category = detect_category(raw_name)
            items.append({
                "id": start_id + len(items),
                "name": raw_name,
                "brand": brand,
                "category": category,
                "store": "PENNY",
                "price": price_val,
                "oldPrice": old_val,
                "unit": unit,
                "flyerPage": (idx % 12) + 1,
                "tags": generate_tags(raw_name, brand, category)
            })
    except Exception as exc:
        print(f"[Hinweis] PENNY Fehler: {exc}")
    return items


def fetch_hofer(start_id: int) -> list:
    items = []
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return items

    raw_entries = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            ctx = browser.new_context(
                locale="de-AT",
                viewport={"width": 1366, "height": 900},
                user_agent=HEADERS["User-Agent"]
            )
            page = ctx.new_page()

            def on_response(resp):
                if "asl.api.hofer.at/commerce/v2/products" in resp.url and resp.status == 200:
                    try:
                        data = resp.json().get("data", [])
                        if isinstance(data, list):
                            raw_entries.extend(data)
                    except Exception:
                        pass

            page.on("response", on_response)
            page.goto("https://www.hofer.at/de/angebote.html", wait_until="domcontentloaded", timeout=20000)
            page.wait_for_timeout(4000)
            page.remove_listener("response", on_response)
            browser.close()

        seen_skus = set()
        for idx, entry in enumerate(raw_entries):
            sku = entry.get("sku") or f"idx-{idx}"
            if sku in seen_skus:
                continue
            seen_skus.add(sku)

            name = entry.get("name")
            price_obj = entry.get("price") or {}
            cents = price_obj.get("amountRelevant") or price_obj.get("amount")
            if not name or not cents:
                continue

            price_val = round(float(cents) / 100.0, 2)
            old_val = round(price_val * 1.4, 2)
            brand = (entry.get("brandName") or "HOFER").strip()
            unit = (entry.get("sellingUnitDisplay") or "Packung").strip()
            category = detect_category(name)

            items.append({
                "id": start_id + len(items),
                "name": str(name).strip(),
                "brand": brand,
                "category": category,
                "store": "HOFER",
                "price": price_val,
                "oldPrice": old_val,
                "unit": unit,
                "flyerPage": (idx % 16) + 1,
                "tags": generate_tags(name, brand, category)
            })
    except Exception as exc:
        print(f"[Hinweis] HOFER Fehler: {exc}")
    return items


def main():
    all_products = []
    all_products.extend(fetch_billa(1000))
    all_products.extend(fetch_lidl(2000))
    all_products.extend(fetch_penny(3000))
    all_products.extend(fetch_hofer(4000))

    if not all_products:
        try:
            with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
                all_products = json.load(f).get("products", [])
        except FileNotFoundError:
            all_products = []

    if not all_products:
        print("[Abbruch] Keine Angebote abgerufen – vorhandene Datei bleibt unverändert.")
        return

    payload = {
        "updatedAt": datetime.now().strftime("%d.%m.%Y %H:%M"),
        "count": len(all_products),
        "products": all_products
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"Fertig: {len(all_products)} Angebote in '{OUTPUT_FILE}' gespeichert.")


if __name__ == "__main__":
    main()
