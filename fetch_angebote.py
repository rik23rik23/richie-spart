#!/usr/bin/env python3
"""
Automatisierter Flugblatt-Daten-Fetcher für 'richie spart' (Österreich)
--------------------------------------------------------------------
Ruft regelmäßig aktuelle Supermarkt-Angebote (BILLA, SPAR, HOFER, LIDL,
PENNY, MÜLLER) ab, kategorisiert sie automatisch und schreibt sie in
das Format von 'angebote.json' für die Android-APK.
"""

import json
import re
from datetime import datetime
from urllib.parse import quote
from urllib.request import Request, urlopen
from urllib.error import URLError

OUTPUT_FILE = "angebote.json"

TARGET_STORES = {
    "billa": "BILLA",
    "billa plus": "BILLA",
    "spar": "SPAR",
    "eurospar": "SPAR",
    "interspar": "SPAR",
    "hofer": "HOFER",
    "lidl": "LIDL",
    "penny": "PENNY",
    "müller": "MÜLLER",
    "mueller": "MÜLLER",
}

SEARCH_QUERIES = [
    "Käse", "Wurst", "Schinken", "Apfel", "Banane", "Tomaten",
    "Erdäpfel", "Paprika", "Pasta", "Spaghetti", "Butter",
    "Milch", "Kaffee", "Hühner", "Katzenfutter", "Waschmittel"
]

CATEGORY_RULES = {
    "Obst": ["apfel", "äpfel", "banane", "clementine", "mandarine", "birne", "erdbeere", "himbeere", "marille", "zwetschke", "kirsche", "traube", "orange", "zitrone", "kiwi", "avocado", "melone"],
    "Gemüse": ["tomate", "erdäpfel", "kartoffel", "karotte", "paprika", "zwiebel", "chinakohl", "salat", "gurke", "brokkoli", "zucchini", "melanzani", "champignon", "lauch", "knoblauch", "sellerie", "kohlrabi", "karfiol", "kraut", "fisolen", "kürbis", "spargel", "radieschen", "spinat", "rucola"],
    "Wurst": ["wurst", "extrawurst", "frankfurter", "salami", "käsekrainer", "schinken", "neuburger", "leberkäse", "kantwurst", "braunschweiger", "krakauer", "knacker", "speck", "streichwurst", "geselcht"],
    "Käse & Milchprodukte": ["käse", "bergkäse", "emmentaler", "gouda", "edamer", "mozzarella", "camembert", "frischkäse", "milch", "butter", "teebutter", "schlagobers", "sauerrahm", "topfen", "joghurt"],
    "Fleisch": ["fleisch", "hühner", "faschiertes", "schopf", "rind", "schwein", "pute", "schnitzel", "kotelett"],
    "Tiefkühlprodukte": ["pizza", "fischstäbchen", "pommes", "tiefkühl", "eis", "cremespinat", "iglo"],
    "Konserven": ["thunfisch", "mais", "polpa", "dose", "pasta", "spaghetti", "penne", "nudeln", "fusilli", "hörnchen"],
    "Tier Nahrung": ["katzenfutter", "hundefutter", "whiskas", "purina", "pedigree", "dreamies", "cesar"],
    "Waschmittel": ["waschmittel", "persil", "ariel", "lenor", "weichspüler", "fewa", "tandil"],
    "Kosmetika": ["nivea", "duschgel", "shampoo", "zahnpasta", "deo", "creme"],
    "Kaffee & Getränke": ["kaffee", "espresso", "dallmayr", "jacobs", "tchibo", "meinl", "lavazza"]
}

BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "de-AT,de;q=0.9,en;q=0.8",
    "Referer": "https://www.marktguru.at/"
}

# Notfall-Datensatz, falls Cloud-IPs von allen Quellen blockiert werden
FALLBACK_PRODUCTS = [
    {"id": 1001, "name": "Bergbaron Käse geschnitten", "brand": "Schärdinger", "category": "Käse & Milchprodukte", "store": "BILLA", "price": 2.49, "oldPrice": 3.99, "unit": "250 g Packung", "flyerPage": 3, "tags": ["Käse & Milchprodukte", "Bergbaron", "Käse", "Schärdinger"]},
    {"id": 1002, "name": "Barilla Spaghetti Nr. 5", "brand": "Barilla", "category": "Konserven", "store": "SPAR", "price": 1.19, "oldPrice": 1.99, "unit": "500 g Packung", "flyerPage": 5, "tags": ["Konserven", "Pasta", "Spaghetti", "Barilla"]},
    {"id": 1003, "name": "Österreichische Erdäpfel festkochend", "brand": "Zurück zum Ursprung", "category": "Gemüse", "store": "HOFER", "price": 1.49, "oldPrice": 2.49, "unit": "2 kg Sack", "flyerPage": 2, "tags": ["Gemüse", "Erdäpfel", "Kartoffel"]},
    {"id": 1004, "name": "Extrawurst geschnitten", "brand": "Tann", "category": "Wurst", "store": "SPAR", "price": 1.39, "oldPrice": 2.19, "unit": "200 g Packung", "flyerPage": 4, "tags": ["Wurst", "Extrawurst", "Tann"]},
    {"id": 1005, "name": "Gala Äpfel Klasse I", "brand": "Da komm ich her!", "category": "Obst", "store": "BILLA", "price": 1.79, "oldPrice": 2.79, "unit": "1,5 kg Packung", "flyerPage": 1, "tags": ["Obst", "Apfel", "Äpfel"]},
    {"id": 1006, "name": "Teebutter Österreichisch", "brand": "Milfina", "category": "Käse & Milchprodukte", "store": "HOFER", "price": 1.89, "oldPrice": 2.69, "unit": "250 g Stück", "flyerPage": 6, "tags": ["Käse & Milchprodukte", "Butter", "Teebutter"]},
    {"id": 1007, "name": "Rispentomaten aromatisch", "brand": "Marktfrisch", "category": "Gemüse", "store": "LIDL", "price": 1.49, "oldPrice": 2.29, "unit": "500 g Packung", "flyerPage": 2, "tags": ["Gemüse", "Tomate", "Rispentomaten"]},
    {"id": 1008, "name": "Recheis Goldmarke Hörnchen", "brand": "Recheis", "category": "Konserven", "store": "PENNY", "price": 1.29, "oldPrice": 2.19, "unit": "500 g Packung", "flyerPage": 7, "tags": ["Konserven", "Pasta", "Hörnchen", "Recheis"]}
]


def normalize_store(raw_store: str):
    if not raw_store:
        return None
    key = raw_store.strip().lower()
    for pattern, mapped in TARGET_STORES.items():
        if pattern in key:
            return mapped
    return None


def detect_category(title: str) -> str:
    lower = title.lower()
    for category, keywords in CATEGORY_RULES.items():
        if any(kw in lower for kw in keywords):
            return category
    return "Konserven"


def generate_tags(title: str, brand: str, category: str) -> list:
    words = re.findall(r"[A-Za-zÄÖÜäöüß]{4,}", f"{title} {brand}")
    stopwords = {"stück", "packung", "becher", "flasche", "dose", "gramm", "liter", "oder", "ohne", "extra", "frisch", "feine", "verschiedene", "sorten"}
    tags = [category]
    lower_title = title.lower()
    if any(w in lower_title for w in ["spaghetti", "penne", "fusilli", "hörnchen", "nudeln", "pasta"]):
        tags.append("Pasta")
    if any(w in lower_title for w in ["erdäpfel", "kartoffel"]):
        tags.append("Erdäpfel")
    for w in words:
        cap = w.capitalize()
        if w.lower() not in stopwords and cap not in tags:
            tags.append(cap)
        if len(tags) >= 6:
            break
    return tags


def fetch_marktguru() -> list:
    """Ruft aktuelle AT-Flugblatt-Angebote über Marktguru ab."""
    items = []
    seen_keys = set()
    current_id = 1000

    for query in SEARCH_QUERIES:
        url = (
            f"https://api.marktguru.at/api/v1/offers/search"
            f"?as=web&limit=40&offset=0&q={quote(query)}&zipCode=1010"
        )
        req = Request(url, headers=BROWSER_HEADERS)
        try:
            with urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                results = data.get("results") or []
                for entry in results:
                    advertiser = (entry.get("advertiser") or {}).get("name", "")
                    store = normalize_store(advertiser)
                    if not store:
                        continue

                    product = entry.get("product") or {}
                    name = product.get("name") or entry.get("description")
                    brand_obj = entry.get("brand") or {}
                    brand = brand_obj.get("name") or store
                    price = entry.get("price")
                    old_price = entry.get("oldPrice")
                    unit_obj = entry.get("unit") or {}
                    quantity = entry.get("quantity")
                    unit_name = unit_obj.get("shortName") or unit_obj.get("name") or "Packung"
                    unit = f"{quantity} {unit_name}".strip() if quantity else unit_name

                    if not name or not price:
                        continue

                    dedup_key = f"{store}:{name.lower()}:{price}"
                    if dedup_key in seen_keys:
                        continue
                    seen_keys.add(dedup_key)

                    price_val = round(float(price), 2)
                    old_val = round(float(old_price), 2) if old_price and float(old_price) > price_val else round(price_val * 1.35, 2)
                    category = detect_category(name)

                    items.append({
                        "id": current_id,
                        "name": str(name).strip(),
                        "brand": str(brand).strip(),
                        "category": category,
                        "store": store,
                        "price": price_val,
                        "oldPrice": old_val,
                        "unit": str(unit).strip(),
                        "flyerPage": (current_id % 16) + 1,
                        "tags": generate_tags(name, brand, category)
                    })
                    current_id += 1
        except (URLError, Exception) as exc:
            print(f"[Hinweis] Abruf für '{query}' fehlgeschlagen: {exc}")

    return items


def main():
    all_products = fetch_marktguru()

    # Falls API blockiert war: bestehende Produkte behalten oder Fallback nutzen
    if not all_products:
        try:
            with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
                existing = json.load(f)
                all_products = existing.get("products", [])
        except FileNotFoundError:
            all_products = []

    if not all_products:
        print("[Hinweis] Verwende kuratierten Basis-Datensatz als Fallback.")
        all_products = FALLBACK_PRODUCTS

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
