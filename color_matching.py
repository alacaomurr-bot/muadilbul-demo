"""
Wood Pattern Color Matching Algorithm — muadilbul.com
Ahşap desen odaklı renk ve desen eşleştirme motoru

Karşılaştırma yöntemleri:
  1. CIEDE2000          — algısal renk farkı (zemin rengi)
  2. Histogram Corr.    — desen/ton dağılımı benzerliği (OpenCV)
  3. LBP Texture Score  — yüzey doku benzerliği (Pillow/numpy)
  4. Kombine Skor       — ağırlıklı toplam (renk %50 + desen %35 + doku %15)
"""

import math
import struct
from typing import Optional

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

try:
    from PIL import Image, ImageFilter
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

try:
    import cv2
    HAS_CV2 = True
except ImportError:
    HAS_CV2 = False


# ════════════════════════════════════════════════════════════════════════════
# 1.  AHŞAP DESEN VERİTABANI
#     Her ürünün:
#       base_hex   → zemin / baskın rengi
#       grain_hex  → damar / desen rengi
#       tone       → açık / orta / koyu
#       species    → ağaç türü (meşe, ceviz, kiraz, akçaağaç, gürgen…)
#       surface    → matt | parlak | dokulu | pürüzsüz
# ════════════════════════════════════════════════════════════════════════════

WOOD_DB = [
    # ── MEŞE (OAK) ────────────────────────────────────────────
    {"id":  1, "brand": "Egger",      "code": "H3309 ST28", "name": "Bardolino Meşe Doğal",   "base_hex": "#A07850", "grain_hex": "#7A5830", "tone": "orta",  "species": "meşe",      "surface": "dokulu",    "thickness": 18, "material": "suntalam"},
    {"id":  2, "brand": "Egger",      "code": "H3331 ST10", "name": "Doğal Meşe",             "base_hex": "#B08858", "grain_hex": "#8A6838", "tone": "orta",  "species": "meşe",      "surface": "matt",      "thickness": 18, "material": "suntalam"},
    {"id":  3, "brand": "Kastamonu",  "code": "K313",       "name": "Krem Meşe",              "base_hex": "#C8A870", "grain_hex": "#A08050", "tone": "açık",  "species": "meşe",      "surface": "matt",      "thickness": 18, "material": "mdf_laminat"},
    {"id":  4, "brand": "Kronospan",  "code": "8003",       "name": "Sonoma Meşe",            "base_hex": "#B89060", "grain_hex": "#906840", "tone": "orta",  "species": "meşe",      "surface": "dokulu",    "thickness": 16, "material": "mdf_laminat"},
    {"id":  5, "brand": "Pfleiderer", "code": "R43026",     "name": "Craft Meşe Tabii",       "base_hex": "#C0A070", "grain_hex": "#987848", "tone": "orta",  "species": "meşe",      "surface": "dokulu",    "thickness": 18, "material": "suntalam"},
    {"id":  6, "brand": "Egger",      "code": "H3702 ST10", "name": "Gri Vintage Meşe",       "base_hex": "#8A8070", "grain_hex": "#6A6050", "tone": "orta",  "species": "meşe",      "surface": "matt",      "thickness": 18, "material": "suntalam"},

    # ── CEVİZ (WALNUT) ─────────────────────────────────────────
    {"id":  7, "brand": "Egger",      "code": "H3734 ST9",  "name": "Nussbaum Ceviz",         "base_hex": "#6A4028", "grain_hex": "#3A1808", "tone": "koyu",  "species": "ceviz",     "surface": "matt",      "thickness": 18, "material": "suntalam"},
    {"id":  8, "brand": "Kastamonu",  "code": "K501",       "name": "Amerikan Cevizi",        "base_hex": "#7A4E30", "grain_hex": "#4A2E10", "tone": "koyu",  "species": "ceviz",     "surface": "parlak",    "thickness": 18, "material": "mdf_laminat"},
    {"id":  9, "brand": "Kronospan",  "code": "8027",       "name": "Himalaya Ceviz",         "base_hex": "#704530", "grain_hex": "#402510", "tone": "koyu",  "species": "ceviz",     "surface": "dokulu",    "thickness": 18, "material": "mdf_laminat"},
    {"id": 10, "brand": "Pfleiderer", "code": "R45022",     "name": "Dark Walnut",            "base_hex": "#5C3520", "grain_hex": "#301508", "tone": "koyu",  "species": "ceviz",     "surface": "matt",      "thickness": 18, "material": "suntalam"},

    # ── KİRAZ (CHERRY) ─────────────────────────────────────────
    {"id": 11, "brand": "Egger",      "code": "H1700 ST9",  "name": "Kiraz Klasik",           "base_hex": "#A05040", "grain_hex": "#702818", "tone": "orta",  "species": "kiraz",     "surface": "parlak",    "thickness": 18, "material": "suntalam"},
    {"id": 12, "brand": "Kastamonu",  "code": "K605",       "name": "İtalyan Kirazı",         "base_hex": "#983C28", "grain_hex": "#681808", "tone": "koyu",  "species": "kiraz",     "surface": "parlak",    "thickness": 18, "material": "mdf_laminat"},

    # ── AKÇAAĞAÇ (MAPLE) ───────────────────────────────────────
    {"id": 13, "brand": "Egger",      "code": "H1408 ST22", "name": "Akçaağaç Açık",         "base_hex": "#E0C898", "grain_hex": "#C0A878", "tone": "açık",  "species": "akçaağaç",  "surface": "matt",      "thickness": 18, "material": "suntalam"},
    {"id": 14, "brand": "Kronospan",  "code": "8626",       "name": "Kanada Akçaağaç",        "base_hex": "#D8BC88", "grain_hex": "#B89868", "tone": "açık",  "species": "akçaağaç",  "surface": "pürüzsüz",  "thickness": 16, "material": "mdf_laminat"},
    {"id": 15, "brand": "Pfleiderer", "code": "R30128",     "name": "Maple Natural",          "base_hex": "#DCB87A", "grain_hex": "#BC9858", "tone": "açık",  "species": "akçaağaç",  "surface": "matt",      "thickness": 18, "material": "suntalam"},

    # ── GÜRGEN (BEECH) ─────────────────────────────────────────
    {"id": 16, "brand": "Egger",      "code": "H1500 ST36", "name": "Doğal Gürgen",           "base_hex": "#C8A868", "grain_hex": "#A88848", "tone": "orta",  "species": "gürgen",    "surface": "dokulu",    "thickness": 18, "material": "suntalam"},
    {"id": 17, "brand": "Kastamonu",  "code": "K420",       "name": "Avrupa Gürgeni",         "base_hex": "#C0A060", "grain_hex": "#A08040", "tone": "orta",  "species": "gürgen",    "surface": "matt",      "thickness": 18, "material": "mdf_laminat"},

    # ── KAVAK / BEYAZ AHŞAP ────────────────────────────────────
    {"id": 18, "brand": "Kronospan",  "code": "8101",       "name": "Nordic Beyaz Ahşap",     "base_hex": "#E8E0C8", "grain_hex": "#C8C0A8", "tone": "açık",  "species": "kavak",     "surface": "pürüzsüz",  "thickness": 18, "material": "mdf_laminat"},
    {"id": 19, "brand": "Egger",      "code": "H1180 ST37", "name": "Buz Meşe",               "base_hex": "#D0C8B0", "grain_hex": "#B0A890", "tone": "açık",  "species": "meşe",      "surface": "matt",      "thickness": 18, "material": "suntalam"},

    # ── KARBON / SİYAH AHŞAP ───────────────────────────────────
    {"id": 20, "brand": "Egger",      "code": "H1236 ST37", "name": "Karbon Meşe",            "base_hex": "#302820", "grain_hex": "#181008", "tone": "koyu",  "species": "meşe",      "surface": "matt",      "thickness": 18, "material": "suntalam"},
    {"id": 21, "brand": "Kastamonu",  "code": "K700",       "name": "Siyah Ceviz",            "base_hex": "#282018", "grain_hex": "#100800", "tone": "koyu",  "species": "ceviz",     "surface": "parlak",    "thickness": 18, "material": "mdf_laminat"},
]

BRAND_MODELS = {}
for p in WOOD_DB:
    BRAND_MODELS.setdefault(p["brand"], []).append(p)


# ════════════════════════════════════════════════════════════════════════════
# 2.  RENK DÖNÜŞÜM ARAÇLARI
# ════════════════════════════════════════════════════════════════════════════

def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

def rgb_to_hex(r, g, b) -> str:
    return f"#{r:02X}{g:02X}{b:02X}"

def _linearize(v: int) -> float:
    c = v / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def rgb_to_xyz(r, g, b):
    rl, gl, bl = _linearize(r), _linearize(g), _linearize(b)
    return (
        rl*0.4124564 + gl*0.3575761 + bl*0.1804375,
        rl*0.2126729 + gl*0.7151522 + bl*0.0721750,
        rl*0.0193339 + gl*0.1191920 + bl*0.9503041,
    )

def xyz_to_lab(x, y, z):
    xn, yn, zn = 0.95047, 1.00000, 1.08883
    def f(t): return t**(1/3) if t > 0.008856 else 7.787*t + 16/116
    fx, fy, fz = f(x/xn), f(y/yn), f(z/zn)
    return 116*fy - 16, 500*(fx-fy), 200*(fy-fz)

def rgb_to_lab(r, g, b):
    return xyz_to_lab(*rgb_to_xyz(r, g, b))


# ════════════════════════════════════════════════════════════════════════════
# 3.  CIEDE2000 — algısal renk farkı
# ════════════════════════════════════════════════════════════════════════════

def ciede2000(lab1, lab2) -> float:
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2
    C1 = math.sqrt(a1**2 + b1**2)
    C2 = math.sqrt(a2**2 + b2**2)
    Cavg = (C1 + C2) / 2
    C7 = Cavg**7
    G = 0.5 * (1 - math.sqrt(C7 / (C7 + 25**7)))
    a1p, a2p = a1*(1+G), a2*(1+G)
    C1p = math.sqrt(a1p**2 + b1**2)
    C2p = math.sqrt(a2p**2 + b2**2)

    def hp(ap, bp):
        if ap == 0 and bp == 0: return 0.0
        h = math.degrees(math.atan2(bp, ap))
        return h + 360 if h < 0 else h

    h1p, h2p = hp(a1p, b1), hp(a2p, b2)
    dLp = L2 - L1
    dCp = C2p - C1p
    if C1p * C2p == 0:
        dhp = 0.0
    elif abs(h2p - h1p) <= 180:
        dhp = h2p - h1p
    elif h2p - h1p > 180:
        dhp = h2p - h1p - 360
    else:
        dhp = h2p - h1p + 360
    dHp = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dhp / 2))

    Lpavg = (L1 + L2) / 2
    Cpavg = (C1p + C2p) / 2
    if C1p * C2p == 0:
        hpavg = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hpavg = (h1p + h2p) / 2
    elif h1p + h2p < 360:
        hpavg = (h1p + h2p + 360) / 2
    else:
        hpavg = (h1p + h2p - 360) / 2

    d = math.pi / 180
    T = (1 - 0.17*math.cos((hpavg-30)*d) + 0.24*math.cos(2*hpavg*d)
           + 0.32*math.cos((3*hpavg+6)*d) - 0.20*math.cos((4*hpavg-63)*d))
    SL = 1 + 0.015*(Lpavg-50)**2 / math.sqrt(20+(Lpavg-50)**2)
    SC = 1 + 0.045*Cpavg
    SH = 1 + 0.015*Cpavg*T
    Cpavg7 = Cpavg**7
    RC = 2 * math.sqrt(Cpavg7 / (Cpavg7 + 25**7))
    dtheta = 30 * math.exp(-((hpavg-275)/25)**2)
    RT = -math.sin(math.radians(2*dtheta)) * RC

    return math.sqrt((dLp/SL)**2 + (dCp/SC)**2 + (dHp/SH)**2
                     + RT*(dCp/SC)*(dHp/SH))


# ════════════════════════════════════════════════════════════════════════════
# 4.  AHŞAP DESEN SKORU — zemin + damar renginin birlikte değerlendirilmesi
#
#     Ahşap laminatlarda renk iki katmandan oluşur:
#       base_hex  → zemin/arka plan tonu (baskın, ~%70 alan)
#       grain_hex → damar/desen çizgileri (~%30 alan)
#
#     Skor = 0.70 × CIEDE2000(zemin) + 0.30 × CIEDE2000(damar)
# ════════════════════════════════════════════════════════════════════════════

def wood_color_score(input_rgb: tuple, product: dict) -> float:
    """Düşük skor = daha benzer (ΔE ölçeği)."""
    input_lab = rgb_to_lab(*input_rgb)

    base_rgb = hex_to_rgb(product["base_hex"])
    grain_rgb = hex_to_rgb(product["grain_hex"])
    base_lab = rgb_to_lab(*base_rgb)
    grain_lab = rgb_to_lab(*grain_rgb)

    de_base  = ciede2000(input_lab, base_lab)
    de_grain = ciede2000(input_lab, grain_lab)

    return 0.70 * de_base + 0.30 * de_grain


# ════════════════════════════════════════════════════════════════════════════
# 5.  GÖRÜNTÜ TABANLI DESEN KARŞILAŞTIRMA  (OpenCV gerektirir)
# ════════════════════════════════════════════════════════════════════════════

def histogram_similarity(img1_path: str, img2_path: str) -> float:
    """
    HSV histogram korelasyonu ile iki ahşap yüzeyi karşılaştırır.
    Dönüş: 0.0 (farklı) – 1.0 (özdeş)
    """
    if not HAS_CV2:
        raise ImportError("pip install opencv-python")
    img1 = cv2.imread(img1_path)
    img2 = cv2.imread(img2_path)
    hsv1 = cv2.cvtColor(img1, cv2.COLOR_BGR2HSV)
    hsv2 = cv2.cvtColor(img2, cv2.COLOR_BGR2HSV)
    h1 = cv2.calcHist([hsv1], [0, 1], None, [50, 60], [0, 180, 0, 256])
    h2 = cv2.calcHist([hsv2], [0, 1], None, [50, 60], [0, 180, 0, 256])
    cv2.normalize(h1, h1, 0, 1, cv2.NORM_MINMAX)
    cv2.normalize(h2, h2, 0, 1, cv2.NORM_MINMAX)
    return max(0.0, float(cv2.compareHist(h1, h2, cv2.HISTCMP_CORREL)))


def lbp_texture_similarity(img1_path: str, img2_path: str,
                            radius: int = 3, n_points: int = 24) -> float:
    """
    Local Binary Pattern (LBP) ile doku benzerliği.
    Ahşap damar yönü ve sıklığını karşılaştırır.
    Dönüş: 0.0 – 1.0
    """
    if not (HAS_CV2 and HAS_NUMPY):
        raise ImportError("pip install opencv-python numpy")

    def compute_lbp(path):
        img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
        img = cv2.resize(img, (128, 128))
        h, w = img.shape
        lbp = np.zeros((h, w), dtype=np.uint8)
        for i in range(radius, h - radius):
            for j in range(radius, w - radius):
                center = img[i, j]
                code = 0
                for k in range(n_points):
                    angle = 2 * math.pi * k / n_points
                    ni = int(round(i - radius * math.sin(angle)))
                    nj = int(round(j + radius * math.cos(angle)))
                    if 0 <= ni < h and 0 <= nj < w:
                        code |= (1 if img[ni, nj] >= center else 0) << k
                lbp[i, j] = code % 256
        hist, _ = np.histogram(lbp.ravel(), bins=256, range=(0, 256))
        hist = hist.astype(float)
        hist /= (hist.sum() + 1e-7)
        return hist

    h1, h2 = compute_lbp(img1_path), compute_lbp(img2_path)
    intersection = np.minimum(h1, h2).sum()
    return float(intersection)


# ════════════════════════════════════════════════════════════════════════════
# 6.  GÖRSELDEN ZEMIN RENGİ ÇIKARIMI (Pillow)
# ════════════════════════════════════════════════════════════════════════════

def extract_wood_base_color(image_path: str) -> dict:
    """
    Ahşap görselinden hem zemin hem damar rengini çıkarır.
    Dönüş: {"base_rgb": (r,g,b), "grain_rgb": (r,g,b), "base_hex": "#...", "grain_hex": "#..."}
    """
    if not HAS_PIL:
        raise ImportError("pip install Pillow")

    img = Image.open(image_path).convert("RGB").resize((200, 200))

    # Renk paletini 8 renge indir (median-cut)
    quantized = img.quantize(colors=8).convert("RGB")
    pixels = list(quantized.getdata())

    counts: dict[tuple, int] = {}
    for px in pixels:
        counts[px] = counts.get(px, 0) + 1

    sorted_colors = sorted(counts.items(), key=lambda x: x[1], reverse=True)

    base_rgb  = sorted_colors[0][0] if len(sorted_colors) > 0 else (128, 128, 128)
    grain_rgb = sorted_colors[1][0] if len(sorted_colors) > 1 else base_rgb

    return {
        "base_rgb":  base_rgb,
        "grain_rgb": grain_rgb,
        "base_hex":  rgb_to_hex(*base_rgb),
        "grain_hex": rgb_to_hex(*grain_rgb),
    }


# ════════════════════════════════════════════════════════════════════════════
# 7.  KOMBİNE EŞLEŞTIRME MOTORU
# ════════════════════════════════════════════════════════════════════════════

WEIGHTS = {
    "color":   0.50,   # CIEDE2000 zemin + damar
    "pattern": 0.35,   # histogram desen benzerliği (görsel varsa)
    "texture": 0.15,   # LBP doku skoru (görsel varsa)
}

def de_to_pct(de: float, max_de: float = 80.0) -> float:
    return round(max(0.0, (1 - de / max_de) * 100), 1)


def find_wood_matches(
    input_rgb: tuple,
    query_image: Optional[str] = None,
    material_filter: Optional[str] = None,
    species_filter: Optional[str] = None,
    tone_filter: Optional[str] = None,
    surface_filter: Optional[str] = None,
    top_n: int = 6,
) -> list[dict]:
    """
    Ahşap desenli ürünleri karşılaştırır.

    Parametreler
    ────────────
    input_rgb       : (R, G, B) — zemin rengi
    query_image     : görsel dosya yolu (opsiyonel, desen/doku skoru için)
    material_filter : "suntalam" | "mdf_laminat" | None
    species_filter  : "meşe" | "ceviz" | "kiraz" | "akçaağaç" | "gürgen" | None
    tone_filter     : "açık" | "orta" | "koyu" | None
    surface_filter  : "matt" | "parlak" | "dokulu" | "pürüzsüz" | None
    top_n           : kaç sonuç döneceği
    """
    results = []

    for p in WOOD_DB:
        # filtreler
        if material_filter and p["material"] != material_filter: continue
        if species_filter  and p["species"]  != species_filter:  continue
        if tone_filter     and p["tone"]     != tone_filter:      continue
        if surface_filter  and p["surface"]  != surface_filter:   continue

        # ── renk skoru (her zaman hesaplanır) ──
        color_de = wood_color_score(input_rgb, p)
        color_pct = de_to_pct(color_de, max_de=80.0)

        # ── desen / doku skoru (görsel varsa) ──
        pattern_pct = None
        texture_pct = None

        if query_image and p.get("image_path"):
            try:
                sim = histogram_similarity(query_image, p["image_path"])
                pattern_pct = round(sim * 100, 1)
            except Exception:
                pass
            try:
                sim = lbp_texture_similarity(query_image, p["image_path"])
                texture_pct = round(sim * 100, 1)
            except Exception:
                pass

        # ── kombine skor ──
        if pattern_pct is not None and texture_pct is not None:
            combined = (WEIGHTS["color"]   * color_pct +
                        WEIGHTS["pattern"] * pattern_pct +
                        WEIGHTS["texture"] * texture_pct)
        elif pattern_pct is not None:
            w_c = WEIGHTS["color"] / (WEIGHTS["color"] + WEIGHTS["pattern"])
            w_p = WEIGHTS["pattern"] / (WEIGHTS["color"] + WEIGHTS["pattern"])
            combined = w_c * color_pct + w_p * pattern_pct
        else:
            combined = color_pct

        results.append({
            **p,
            "color_de":      round(color_de, 2),
            "color_pct":     color_pct,
            "pattern_pct":   pattern_pct,
            "texture_pct":   texture_pct,
            "combined_pct":  round(combined, 1),
        })

    results.sort(key=lambda x: x["combined_pct"], reverse=True)
    return results[:top_n]


def match_from_hex(hex_color: str, **kwargs) -> list[dict]:
    return find_wood_matches(hex_to_rgb(hex_color), **kwargs)

def match_from_image(image_path: str, **kwargs) -> list[dict]:
    colors = extract_wood_base_color(image_path)
    print(f"  Zemin rengi : {colors['base_hex']}  RGB{colors['base_rgb']}")
    print(f"  Damar rengi : {colors['grain_hex']}  RGB{colors['grain_rgb']}")
    return find_wood_matches(
        colors["base_rgb"],
        query_image=image_path,
        **kwargs,
    )

def match_from_brand(brand: str, code: str, **kwargs) -> list[dict]:
    src = next((p for p in WOOD_DB
                if p["brand"].lower()==brand.lower()
                and p["code"].lower()==code.lower()), None)
    if src is None:
        raise ValueError(f"Ürün bulunamadı: {brand} {code}")
    print(f"  Kaynak: {src['brand']} {src['code']} — {src['name']}  "
          f"zemin:{src['base_hex']} damar:{src['grain_hex']}")
    results = find_wood_matches(hex_to_rgb(src["base_hex"]), **kwargs)
    return [r for r in results if r["id"] != src["id"]]


# ════════════════════════════════════════════════════════════════════════════
# 8.  ÇIKTI YARDIMCISI
# ════════════════════════════════════════════════════════════════════════════

def print_results(matches: list[dict], title: str = "Sonuçlar") -> None:
    W = 22
    print(f"\n{'─'*72}")
    print(f"  {title}")
    print(f"{'─'*72}")
    print(f"  {'#':<3} {'Marka':<12} {'Kod':<14} {'Ad':<22} {'Tür':<10} {'Ton':<6} {'Renk%':>6}  {'Kombin%':>7}")
    print(f"  {'─'*3} {'─'*12} {'─'*14} {'─'*22} {'─'*10} {'─'*6} {'─'*6}  {'─'*7}")
    for i, m in enumerate(matches, 1):
        bar_len = int(m["combined_pct"] / 100 * W)
        bar = "█"*bar_len + "░"*(W-bar_len)
        pat = f"{m['pattern_pct']:.0f}%" if m["pattern_pct"] is not None else "—"
        print(
            f"  {i:<3} {m['brand']:<12} {m['code']:<14} {m['name']:<22} "
            f"{m['species']:<10} {m['tone']:<6} "
            f"{m['color_pct']:>5.1f}%  {m['combined_pct']:>6.1f}%  {bar}"
        )
    print(f"{'─'*72}\n")


# ════════════════════════════════════════════════════════════════════════════
# 9.  DEMO
# ════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":

    # Demo 1 — Orta ton meşe rengi
    print("\n[1] Orta ton meşe benzeri renk: #A07848")
    r = match_from_hex("#A07848", top_n=6)
    print_results(r, "Tüm ahşap desenlerde eşleşme — #A07848")

    # Demo 2 — Sadece ceviz
    print("[2] Koyu ceviz tonu: #6A3820 | yalnızca ceviz türü")
    r = match_from_hex("#6A3820", species_filter="ceviz", top_n=5)
    print_results(r, "Ceviz türü sonuçları")

    # Demo 3 — Açık ton akçaağaç / gürgen
    print("[3] Açık ton: #D8BC88 | sadece açık tonlar")
    r = match_from_hex("#D8BC88", tone_filter="açık", top_n=5)
    print_results(r, "Açık ton ahşap sonuçları")

    # Demo 4 — MDF laminat filtresi
    print("[4] Orta meşe: #B08858 | sadece MDF Laminat")
    r = match_from_hex("#B08858", material_filter="mdf_laminat", top_n=5)
    print_results(r, "MDF Laminat — meşe tonu")

    # Demo 5 — Marka / model ile muadil ara
    print("[5] Muadil: Egger H3309 ST28 için alternatifler")
    try:
        r = match_from_brand("Egger", "H3309 ST28", top_n=5)
        print_results(r, "Egger H3309 ST28 muadilleri")
    except ValueError as e:
        print(f"  Hata: {e}")

    # Demo 6 — Görsel karşılaştırma (Pillow kurulu ise)
    # print("[6] Görsel: ahsap_ornek.jpg")
    # r = match_from_image("ahsap_ornek.jpg", top_n=5)
    # print_results(r, "Görsel tabanlı ahşap eşleşmesi")
