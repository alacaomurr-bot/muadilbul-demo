"""
Üretici Katalog Scraper — muadilbul.com
Kastamonu Entegre, Yıldız Entegre ve diğer üreticilerin
web sitelerinden renk/desen verilerini çeker.

ÖNEMLI NOT — CORS ve Tarayıcı Kısıtlaması
─────────────────────────────────────────────────────────
Tarayıcıdan (JavaScript) doğrudan başka sitelere istek
atılamaz; CORS politikası bunu engeller.

Çözüm mimarisi:
  Browser (demo.html)
      │  fetch("/api/products")
      ▼
  Backend Sunucu (Bu Python dosyası / FastAPI)
      │  requests.get("https://www.kastamonu.com.tr/...")
      ▼
  Üretici Sitesi  →  HTML parse  →  renk verisi  →  DB'ye yaz

Bu scraper:
  1. requests + BeautifulSoup ile sayfa çeker
  2. Renk kartlarından hex/kod/isim bilgisini ayrıştırır
  3. Sonuçları yerel JSON / SQLite'a yazar
  4. FastAPI endpoint olarak da kullanılabilir
"""

import json
import time
import re
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin

# pip install requests beautifulsoup4 lxml
try:
    import requests
    from bs4 import BeautifulSoup
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False
    print("[UYARI] pip install requests beautifulsoup4 lxml")


# ════════════════════════════════════════════════════════════════════════════
# 1.  TEMEL HTTP YARDIMCISI
# ════════════════════════════════════════════════════════════════════════════

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def fetch_page(url: str, timeout: int = 15) -> Optional[BeautifulSoup]:
    if not HAS_REQUESTS:
        raise ImportError("pip install requests beautifulsoup4")
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding
        return BeautifulSoup(resp.text, "lxml")
    except Exception as e:
        print(f"  [HATA] {url} → {e}")
        return None


# ════════════════════════════════════════════════════════════════════════════
# 2.  KASTAMANOENTEGREScraper
#
#     Kastamonu Entegre'nin ürün sayfası yapısı:
#     https://www.kastamonuentegre.com.tr/urunler/
#     Her ürün kartında:
#       .product-name  → ürün adı
#       .product-code  → kod (örn. K313)
#       img[data-src]  → görsel (renk tespiti için)
#       .color-hex     → hex kodu (bazı sayfalarda)
# ════════════════════════════════════════════════════════════════════════════

KASTAMONU_BASE = "https://www.kastamonuentegre.com.tr"
KASTAMONU_CATALOG = f"{KASTAMONU_BASE}/urunler/dekoratif-levhalar/"


def scrape_kastamonu() -> list[dict]:
    """
    Kastamonu Entegre ürün kataloğunu çeker.
    Gerçek sitede CSS selectorlar farklı olabilir;
    DevTools → Inspect ile güncel selectorları doğrulayın.
    """
    print("[Kastamonu Entegre] Katalog çekiliyor…")
    soup = fetch_page(KASTAMONU_CATALOG)
    if not soup:
        print("  Sayfa açılamadı — mock veri kullanılıyor")
        return _kastamonu_mock()

    products = []
    # Örnek selector — gerçek sitede güncelleyin
    for card in soup.select(".product-item, .urun-kart, .color-card"):
        try:
            name  = (card.select_one(".product-name, .urun-adi, h3") or {}).get_text(strip=True)
            code  = (card.select_one(".product-code, .urun-kodu, .code") or {}).get_text(strip=True)
            img   = card.select_one("img")
            img_url = img.get("data-src") or img.get("src","") if img else ""
            hex_el  = card.select_one("[data-hex], .hex-code")
            hex_val = hex_el.get("data-hex","") if hex_el else ""

            if not name and not code:
                continue

            products.append({
                "brand":    "Kastamonu",
                "code":     code or "—",
                "name":     name or "—",
                "hex":      hex_val or "#000000",
                "img_url":  urljoin(KASTAMONU_BASE, img_url),
                "material": "mdf_laminat",
                "source":   KASTAMONU_CATALOG,
            })
        except Exception:
            continue

    print(f"  {len(products)} ürün bulundu")
    return products if products else _kastamonu_mock()


def _kastamonu_mock() -> list[dict]:
    """Gerçek scrape başarısız olursa kullanılan bilinen katalog verisi."""
    return [
        {"brand":"Kastamonu","code":"K313","name":"Krem Meşe",      "base_hex":"#C8A870","grain_hex":"#A08050","species":"meşe",  "tone":"açık","surface":"matt",   "material":"mdf_laminat"},
        {"brand":"Kastamonu","code":"K501","name":"Amerikan Cevizi", "base_hex":"#7A4E30","grain_hex":"#4A2E10","species":"ceviz", "tone":"koyu","surface":"parlak", "material":"mdf_laminat"},
        {"brand":"Kastamonu","code":"K605","name":"İtalyan Kirazı",  "base_hex":"#983C28","grain_hex":"#681808","species":"kiraz", "tone":"koyu","surface":"parlak", "material":"mdf_laminat"},
        {"brand":"Kastamonu","code":"K420","name":"Avrupa Gürgeni",  "base_hex":"#C0A060","grain_hex":"#A08040","species":"gürgen","tone":"orta","surface":"matt",   "material":"mdf_laminat"},
        {"brand":"Kastamonu","code":"K700","name":"Siyah Ceviz",     "base_hex":"#282018","grain_hex":"#100800","species":"ceviz", "tone":"koyu","surface":"parlak", "material":"mdf_laminat"},
        {"brand":"Kastamonu","code":"K200","name":"Beyaz",           "base_hex":"#F5F5F0","grain_hex":"#E0E0D8","species":"kavak", "tone":"açık","surface":"pürüzsüz","material":"mdf_laminat"},
    ]


# ════════════════════════════════════════════════════════════════════════════
# 3.  YILDIZ ENTEGRE SCRAPER
#     https://www.yildizentegre.com/tr/urunler
# ════════════════════════════════════════════════════════════════════════════

YILDIZ_BASE    = "https://www.yildizentegre.com"
YILDIZ_CATALOG = f"{YILDIZ_BASE}/tr/urunler"


def scrape_yildiz() -> list[dict]:
    print("[Yıldız Entegre] Katalog çekiliyor…")
    soup = fetch_page(YILDIZ_CATALOG)
    if not soup:
        print("  Sayfa açılamadı — mock veri kullanılıyor")
        return _yildiz_mock()

    products = []
    for card in soup.select(".product-card, .item-urun, .color-item"):
        try:
            name  = (card.select_one("h2,h3,.title,.name") or {}).get_text(strip=True)
            code  = (card.select_one(".code,.sku,[data-code]") or {}).get_text(strip=True)
            style = card.get("style","")
            hex_m = re.search(r'#([0-9a-fA-F]{6})', style)
            hex_val = f"#{hex_m.group(1)}" if hex_m else ""

            if not name and not code:
                continue
            products.append({
                "brand": "Yıldız Entegre", "code": code, "name": name,
                "hex": hex_val, "material": "suntalam", "source": YILDIZ_CATALOG,
            })
        except Exception:
            continue

    print(f"  {len(products)} ürün bulundu")
    return products if products else _yildiz_mock()


def _yildiz_mock() -> list[dict]:
    return [
        {"brand":"Yıldız Entegre","code":"YE-M01","name":"Meşe Natural",     "base_hex":"#B08858","grain_hex":"#8A6838","species":"meşe",     "tone":"orta","surface":"dokulu",   "material":"suntalam"},
        {"brand":"Yıldız Entegre","code":"YE-M02","name":"Gri Meşe",         "base_hex":"#8A8070","grain_hex":"#6A6050","species":"meşe",     "tone":"orta","surface":"matt",     "material":"suntalam"},
        {"brand":"Yıldız Entegre","code":"YE-C01","name":"Ceviz Kahve",      "base_hex":"#6A4028","grain_hex":"#3A1808","species":"ceviz",    "tone":"koyu","surface":"matt",     "material":"suntalam"},
        {"brand":"Yıldız Entegre","code":"YE-A01","name":"Akçaağaç Açık",    "base_hex":"#E0C898","grain_hex":"#C0A878","species":"akçaağaç", "tone":"açık","surface":"pürüzsüz","material":"suntalam"},
        {"brand":"Yıldız Entegre","code":"YE-G01","name":"Doğal Gürgen",     "base_hex":"#C8A868","grain_hex":"#A88848","species":"gürgen",   "tone":"orta","surface":"dokulu",   "material":"suntalam"},
    ]


# ════════════════════════════════════════════════════════════════════════════
# 4.  EGGER SCRAPER  (Resmi API mevcut: egger.com/api)
# ════════════════════════════════════════════════════════════════════════════

EGGER_API = "https://www.egger.com/api/products/search?category=decorative&format=json&lang=tr"


def scrape_egger() -> list[dict]:
    print("[Egger] API çekiliyor…")
    if not HAS_REQUESTS:
        return _egger_mock()
    try:
        resp = requests.get(EGGER_API, headers=HEADERS, timeout=15)
        data = resp.json()
        products = []
        for item in data.get("items", []):
            products.append({
                "brand":    "Egger",
                "code":     item.get("article_no",""),
                "name":     item.get("name_tr") or item.get("name",""),
                "base_hex": item.get("color_hex","#000000"),
                "grain_hex":item.get("grain_hex","#000000"),
                "species":  item.get("wood_species","meşe"),
                "tone":     item.get("tone","orta"),
                "surface":  item.get("surface","matt"),
                "material": "suntalam",
                "img_url":  item.get("image_url",""),
                "source":   EGGER_API,
            })
        print(f"  {len(products)} ürün bulundu")
        return products if products else _egger_mock()
    except Exception as e:
        print(f"  API hatası: {e} — mock veri kullanılıyor")
        return _egger_mock()


def _egger_mock() -> list[dict]:
    return [
        {"brand":"Egger","code":"H3309 ST28","name":"Bardolino Meşe Doğal","base_hex":"#A07850","grain_hex":"#7A5830","species":"meşe",  "tone":"orta","surface":"dokulu",   "material":"suntalam"},
        {"brand":"Egger","code":"H3331 ST10","name":"Doğal Meşe",          "base_hex":"#B08858","grain_hex":"#8A6838","species":"meşe",  "tone":"orta","surface":"matt",     "material":"suntalam"},
        {"brand":"Egger","code":"H3702 ST10","name":"Gri Vintage Meşe",    "base_hex":"#8A8070","grain_hex":"#6A6050","species":"meşe",  "tone":"orta","surface":"matt",     "material":"suntalam"},
        {"brand":"Egger","code":"H3734 ST9", "name":"Nussbaum Ceviz",      "base_hex":"#6A4028","grain_hex":"#3A1808","species":"ceviz", "tone":"koyu","surface":"matt",     "material":"suntalam"},
        {"brand":"Egger","code":"H1408 ST22","name":"Akçaağaç Açık",       "base_hex":"#E0C898","grain_hex":"#C0A878","species":"akçaağaç","tone":"açık","surface":"matt",   "material":"suntalam"},
        {"brand":"Egger","code":"H1236 ST37","name":"Karbon Meşe",         "base_hex":"#302820","grain_hex":"#181008","species":"meşe",  "tone":"koyu","surface":"matt",     "material":"suntalam"},
    ]


# ════════════════════════════════════════════════════════════════════════════
# 5.  KRONOSPAN SCRAPER
# ════════════════════════════════════════════════════════════════════════════

def scrape_kronospan() -> list[dict]:
    print("[Kronospan] Mock veri kullanılıyor (site JS-render gerektirir)")
    return [
        {"brand":"Kronospan","code":"8003","name":"Sonoma Meşe",       "base_hex":"#B89060","grain_hex":"#906840","species":"meşe",    "tone":"orta","surface":"dokulu",   "material":"mdf_laminat"},
        {"brand":"Kronospan","code":"8027","name":"Himalaya Ceviz",    "base_hex":"#704530","grain_hex":"#402510","species":"ceviz",   "tone":"koyu","surface":"dokulu",   "material":"mdf_laminat"},
        {"brand":"Kronospan","code":"8626","name":"Kanada Akçaağaç",   "base_hex":"#D8BC88","grain_hex":"#B89868","species":"akçaağaç","tone":"açık","surface":"pürüzsüz", "material":"mdf_laminat"},
        {"brand":"Kronospan","code":"8101","name":"Nordic Beyaz Ahşap","base_hex":"#E8E0C8","grain_hex":"#C8C0A8","species":"kavak",   "tone":"açık","surface":"pürüzsüz", "material":"mdf_laminat"},
    ]


# ════════════════════════════════════════════════════════════════════════════
# 6.  TÜM ÜRETİCİLERİ BİRLEŞTİR VE KAYDET
# ════════════════════════════════════════════════════════════════════════════

def run_all_scrapers(output_path: str = "catalog.json") -> list[dict]:
    """
    Tüm üreticileri çeker, birleştirir ve JSON'a yazar.
    Bu JSON dosyasını demo.html veya FastAPI backend kullanabilir.
    """
    scrapers = [
        scrape_kastamonu,
        scrape_yildiz,
        scrape_egger,
        scrape_kronospan,
    ]

    all_products = []
    for fn in scrapers:
        try:
            products = fn()
            for i, p in enumerate(products):
                p.setdefault("id", f"{p['brand'][:3].upper()}-{i+1:04d}")
            all_products.extend(products)
            time.sleep(1.5)  # sunucuya nazik ol
        except Exception as e:
            print(f"  [HATA] {fn.__name__}: {e}")

    Path(output_path).write_text(
        json.dumps(all_products, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    print(f"\nToplam {len(all_products)} ürün → {output_path}")
    return all_products


# ════════════════════════════════════════════════════════════════════════════
# 7.  FastAPI ENTEGRASYONU  (pip install fastapi uvicorn)
#
#     Çalıştır:  uvicorn scraper:app --reload
#     Demo'dan:  fetch("http://localhost:8000/api/products")
# ════════════════════════════════════════════════════════════════════════════

try:
    from fastapi import FastAPI
    from fastapi.middleware.cors import CORSMiddleware

    app = FastAPI(title="muadilbul.com Katalog API")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],          # prod'da domain kısıtla
        allow_methods=["GET"],
        allow_headers=["*"],
    )

    _catalog_cache: list[dict] = []

    @app.get("/api/products")
    def get_products(brand: str = "", species: str = "", tone: str = ""):
        global _catalog_cache
        if not _catalog_cache:
            try:
                _catalog_cache = json.loads(Path("catalog.json").read_text("utf-8"))
            except FileNotFoundError:
                _catalog_cache = run_all_scrapers()
        data = _catalog_cache
        if brand:   data = [p for p in data if p.get("brand","").lower() == brand.lower()]
        if species: data = [p for p in data if p.get("species","").lower() == species.lower()]
        if tone:    data = [p for p in data if p.get("tone","").lower() == tone.lower()]
        return {"count": len(data), "products": data}

    @app.post("/api/refresh")
    def refresh_catalog():
        global _catalog_cache
        _catalog_cache = run_all_scrapers()
        return {"message": f"{len(_catalog_cache)} ürün güncellendi"}

except ImportError:
    pass  # FastAPI kurulu değilse atla


# ════════════════════════════════════════════════════════════════════════════
# 8.  CLI DEMO
# ════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("=" * 60)
    print("  muadilbul.com — Üretici Katalog Scraper")
    print("=" * 60)

    products = run_all_scrapers("catalog.json")

    print("\nÖrnek ürünler:")
    for p in products[:6]:
        print(f"  {p['brand']:<18} {p.get('code',''):<14} {p.get('name',''):<25} zemin:{p.get('base_hex','?')}")

    print("""
────────────────────────────────────────────────────────────
  Üretici Entegrasyon Mimarisi:

  [Tarayıcı / demo.html]
        │ fetch("http://localhost:8000/api/products")
        ▼
  [FastAPI  — scraper.py]           ← Bu dosya
        │ requests.get(üretici_sitesi)
        ▼
  [Üretici Siteleri]
        Kastamonu: kastamonuentegre.com.tr
        Yıldız:    yildizentegre.com
        Egger:     egger.com
        Kronospan: kronospan.com.tr

  NOT: Üreticiler sayfalarını JS ile render ediyorsa
       Playwright/Selenium kullanılmalıdır:
       pip install playwright
       playwright install chromium
────────────────────────────────────────────────────────────
""")
