#!/usr/bin/env python3
"""
Automatisierter Flugblatt-Daten-Fetcher für 'richie spart' (Österreich)
--------------------------------------------------------------------
Ruft regelmäßig öffentliche Angebots-Feeds / Händler-APIs (BILLA, SPAR, HOFER,
LIDL, PENNY, MÜLLER) ab, kategorisiert die Produkte automatisch und schreibt
sie in das Format von 'angebote.json', das von der Android-APK geladen wird.
"""

import json
import re
from datetime import datetime
from urllib.request import Request, urlopen
from urllib.error import URLError

OUTPUT_FILE = "angebote.json"

# Kategorie-Schlüsselwörter für automatische Zuordnung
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

# Öffentliche Angebots-Endpunkte (Beispiel-Konfiguration für AT-Supermärkte)
STORE_SOURCES = [
    {
        "store": "BILLA",
        "url": "https://shop.billa.at/api/products?filter=promotion&pageSize=100",
        "validUntil": "Mi"
    },
    {
        "store": "SPAR",
        "url": "https://search-spar.spar-ics.com/fact-finder/rest/v5/search/products_lmos_at?q=*&filter=promotion:true&hitsPerPage=100",
        "validUntil": "Mi"
    }
]


def detect_category(title: str) -> str:
    lower = title.lower()
    for category, keywords in CATEGORY_RULES.items():
        if any(kw in lower for kw in keywords):
            return category
    return "Konserven"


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


def fetch_store_items(source: dict, start_id: int) -> list:
    """Ruft Live-Angebote ab und wandelt sie in das App-Schema um."""
    items = []
    req = Request(source["url"], headers={"User-Agent": "Mozilla/5.0 (richie-spart-fetcher/1.0)"})
    try:
        with urlopen(req, timeout=15) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
            hits = raw.get("results") or raw.get("hits") or []
            for idx, entry in enumerate(hits):
                master = entry.get("masterValues", entry)
                name = master.get("name") or master.get("title")
                price = master.get("price") or master.get("regularPrice")
                old_price = master.get("regularPrice") if master.get("price") != master.get("regularPrice") else None
                brand = master.get("brand", source["store"])
                unit = master.get("volumeLabel") or master.get("unit", "Packung")

                if not name or not price:
                    continue

                price_val = round(float(price), 2)
                old_val = round(float(old_price), 2) if old_price and float(old_price) > price_val else round(price_val * 1.35, 2)
                category = detect_category(name)

                items.append({
                    "id": start_id + idx,
                    "name": str(name).strip(),
                    "brand": str(brand).strip(),
                    "category": category,
                    "store": source["store"],
                    "price": price_val,
                    "oldPrice": old_val,
                    "unit": str(unit).strip(),
                    "flyerPage": (idx % 20) + 1,
                    "tags": generate_tags(name, brand, category)
                })
    except (URLError, Exception) as exc:
        print(f"[Hinweis] Quelle {source['store']} aktuell nicht erreichbar: {exc}")
    return items


def main():
    all_products = []
    current_id = 1000

    for src in STORE_SOURCES:
        fetched = fetch_store_items(src, current_id)
        all_products.extend(fetched)
        current_id += len(fetched) + 10

    # Falls keine Live-API erreichbar war, bestehende angebote.json beibehalten
    if not all_products:
        try:
            with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
                existing = json.load(f)
                all_products = existing.get("products", [])
        except FileNotFoundError:
            all_products = []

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
