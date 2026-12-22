"""Curated Philippine smartphone & tablet catalog and recommendation engine."""

from concurrent.futures import ThreadPoolExecutor
import re
from urllib.parse import quote_plus
import price_fetcher as pf

DEVICES = [
    # Smartphones
    {
        "name": "Redmi Note 14 (8GB/256GB)",
        "type": "phone",
        "brand": "Xiaomi",
        "price_php": 9999,
        "category": "Budget Student Phone",
        "chipset": "MediaTek Helio G99-Ultra",
        "memory": "8GB RAM · 256GB Storage",
        "display": '6.67" FHD+ 120Hz AMOLED (1800 nits)',
        "battery": "5500mAh · 33W Fast Charge",
        "camera": "108MP Main + 20MP Selfie",
        "best_for": "Students needing a smooth 120Hz AMOLED screen, long battery life, and casual gaming under ₱10K.",
        "pros": ["Bright 120Hz AMOLED display", "Big 5500mAh battery", "Great value under ₱10K"],
    },
    {
        "name": "POCO X6 Pro 5G (12GB/512GB)",
        "type": "phone",
        "brand": "POCO",
        "price_php": 16999,
        "category": "Value Gaming Phone",
        "chipset": "MediaTek Dimensity 8300-Ultra (4nm)",
        "memory": "12GB LPDDR5X · 512GB UFS 4.0",
        "display": '6.67" 1.5K 120Hz Flow AMOLED',
        "battery": "5000mAh · 67W Turbo Charging",
        "camera": "64MP OIS Triple Camera",
        "best_for": "Best gaming performance per peso—crushes MLBB, CODM, and Genshin Impact on High/Ultra.",
        "pros": ["Flagship-speed Dimensity 8300-Ultra + UFS 4.0", "Huge 12GB/512GB storage", "Crisp 1.5K 120Hz AMOLED"],
    },
    {
        "name": "Samsung Galaxy A55 5G (8GB/256GB)",
        "type": "phone",
        "brand": "Samsung",
        "price_php": 21990,
        "category": "All-Rounder & Camera",
        "chipset": "Exynos 1480 (4nm)",
        "memory": "8GB RAM · 256GB + microSD slot",
        "display": '6.6" FHD+ 120Hz Super AMOLED',
        "battery": "5000mAh · 25W Fast Charge",
        "camera": "50MP OIS Main + 12MP Ultrawide + 32MP Selfie",
        "best_for": "Everyday reliability, clean One UI software, water resistance (IP67), and great social media photos.",
        "pros": ["IP67 water/dust resistance & metal frame", "4 years of Android updates", "Expandable microSD storage"],
    },
    {
        "name": "POCO F6 5G (12GB/512GB)",
        "type": "phone",
        "brand": "POCO",
        "price_php": 21999,
        "category": "Flagship Killer Gaming",
        "chipset": "Qualcomm Snapdragon 8s Gen 3 (4nm)",
        "memory": "12GB LPDDR5X · 512GB UFS 4.0",
        "display": '6.67" 1.5K 120Hz AMOLED (2400 nits)',
        "battery": "5000mAh · 90W HyperCharge",
        "camera": "50MP Sony IMX882 OIS + 20MP Selfie",
        "best_for": "Hardcore mobile gamers wanting Snapdragon 8-series stability for Genshin Impact Ultra 60fps & CODM.",
        "pros": ["Snapdragon 8s Gen 3 + IceLoop cooling", "90W ultra-fast charging", "Lightweight at 179g"],
    },
    {
        "name": "Xiaomi 14T 5G (12GB/512GB)",
        "type": "phone",
        "brand": "Xiaomi",
        "price_php": 27999,
        "category": "Camera & High-FPS Gaming",
        "chipset": "MediaTek Dimensity 8300-Ultra",
        "memory": "12GB LPDDR5X · 512GB UFS 4.0",
        "display": '6.67" 1.5K 144Hz AMOLED (4000 nits)',
        "battery": "5000mAh · 67W HyperCharge",
        "camera": "50MP Leica Main + 50MP Telephoto + 12MP Ultrawide",
        "best_for": "Users who want both Leica flagship portrait/night photography AND smooth 120–144Hz gaming.",
        "pros": ["Leica lenses with dedicated 2x telephoto", "IP68 water resistance", "144Hz ultra-bright AMOLED"],
    },
    {
        "name": "Samsung Galaxy S24 FE (8GB/256GB)",
        "type": "phone",
        "brand": "Samsung",
        "price_php": 39990,
        "category": "Flagship All-Rounder",
        "chipset": "Exynos 2400e (4nm)",
        "memory": "8GB RAM · 256GB Storage",
        "display": '6.7" FHD+ 120Hz Dynamic AMOLED 2X',
        "battery": "4700mAh · 25W Wired + Wireless",
        "camera": "50MP OIS + 8MP 3x Telephoto + 12MP Ultrawide",
        "best_for": "Professionals and students wanting flagship cameras, wireless charging, Samsung DeX, and 7 years of updates.",
        "pros": ["7 years of OS & security updates", "IP68 + Wireless charging + DeX", "True 3x optical zoom"],
    },
    {
        "name": "Apple iPhone 15 (128GB)",
        "type": "phone",
        "brand": "Apple",
        "price_php": 44990,
        "category": "Video & Apple Ecosystem",
        "chipset": "Apple A16 Bionic",
        "memory": "6GB RAM · 128GB NVMe",
        "display": '6.1" Super Retina XDR OLED (2000 nits)',
        "battery": "All-day battery · USB-C + MagSafe",
        "camera": "48MP Main + 12MP Ultrawide (4K60 Dolby Vision)",
        "best_for": "Content creators, TikTok/Reels video shooting, and users already using a MacBook or iPad.",
        "pros": ["Best-in-class 4K video stabilization", "USB-C & Dynamic Island", "High resale value & 5+ yrs iOS updates"],
    },
    # Tablets
    {
        "name": "Xiaomi Pad 6 (8GB/256GB)",
        "type": "tablet",
        "brand": "Xiaomi",
        "price_php": 16999,
        "category": "Best Value Student Tablet",
        "chipset": "Qualcomm Snapdragon 870",
        "memory": "8GB LPDDR5 · 256GB UFS 3.1",
        "display": '11" 2.8K (2880x1800) 144Hz IPS LCD',
        "battery": "8840mAh · 33W Fast Charge",
        "camera": "13MP Rear + 8MP Centered Front Cam",
        "best_for": "Reading PDFs, Netflix/YouTube, multitasking, and tablet gaming on a student budget.",
        "pros": ["Sharp 2.8K 144Hz screen", "Quad Dolby Atmos speakers", "Snapdragon 870 handles games smoothly"],
    },
    {
        "name": "Apple iPad 10th Gen (64GB Wi-Fi)",
        "type": "tablet",
        "brand": "Apple",
        "price_php": 20990,
        "category": "Budget Apple Student Tablet",
        "chipset": "Apple A14 Bionic",
        "memory": "4GB RAM · 64GB Storage",
        "display": '10.9" Liquid Retina IPS',
        "battery": "Up to 10 hrs · USB-C",
        "camera": "12MP Rear + 12MP Landscape Center Stage",
        "best_for": "College note-taking (GoodNotes/Notability), digital planners, and reliable long-term iPadOS support.",
        "pros": ["Best tablet app ecosystem for school", "Landscape front camera for Zoom", "Smooth A14 performance"],
    },
    {
        "name": "Samsung Galaxy Tab S9 FE (6GB/128GB)",
        "type": "tablet",
        "brand": "Samsung",
        "price_php": 25990,
        "category": "Best Note-Taking Tablet",
        "chipset": "Exynos 1380",
        "memory": "6GB RAM · 128GB + microSD slot",
        "display": '10.9" 90Hz IPS LCD (Vision Booster)',
        "battery": "8000mAh · 45W Fast Charge",
        "camera": "8MP Rear + 12MP Ultrawide Front",
        "best_for": "Students and artists who want a stylus included right in the box—no extra ₱5K–₱7K pen purchase needed!",
        "pros": ["S Pen included free in the box", "IP68 water-resistant tablet & pen", "Samsung DeX desktop mode"],
    },
    {
        "name": "Apple iPad Air 11\" M2 (128GB Wi-Fi)",
        "type": "tablet",
        "brand": "Apple",
        "price_php": 38990,
        "category": "Pro Student & Creative Tablet",
        "chipset": "Apple M2 (8-core CPU / 9-core GPU)",
        "memory": "8GB RAM · 128GB Storage",
        "display": '11" Liquid Retina (P3 Wide Color)',
        "battery": "Up to 10 hrs · USB-C",
        "camera": "12MP Rear + 12MP Landscape Front",
        "best_for": "Digital art (Procreate), video editing, architecture/engineering notes, and laptop-class tablet power.",
        "pros": ["Desktop-class Apple M2 chip", "Supports Apple Pencil Pro & Magic Keyboard", "128GB base storage"],
    },
]


def _mobile_sources(name: str) -> dict:
    clean = name.split("(")[0].strip()
    q = quote_plus(clean)
    return {
        "datablitz": f"https://ecommerce.datablitz.com.ph/search?type=product&q={q}",
        "kimstore": f"https://kimstore.com/search?type=product&q={q}",
        "digitalwalker": f"https://digitalwalker.ph/search?type=product&q={q}",
    }


def recommend_mobile(
    budget_php: int,
    device_type: str = "any",
    use_case: str = "General",
    max_results: int = 3,
) -> dict:
    """Recommends top 2-3 Philippine smartphones or tablets with live store price sync."""
    budget_php = max(int(budget_php or 20000), 8000)
    dtype = device_type.lower()
    use = use_case.lower()

    pool_devs = DEVICES
    if "phone" in dtype or "mobile" in dtype:
        pool_devs = [d for d in DEVICES if d["type"] == "phone"]
    elif "tablet" in dtype or "ipad" in dtype or "pad" in dtype:
        pool_devs = [d for d in DEVICES if d["type"] == "tablet"]

    is_gaming = any(k in use for k in ("gam", "genshin", "codm", "mlbb", "fps", "ultra"))
    is_camera = any(k in use for k in ("cam", "photo", "video", "tiktok", "vlog"))
    is_notes = any(k in use for k in ("note", "draw", "art", "school", "study", "pdf", "student"))

    def _score(d: dict) -> float:
        p = d["price_php"]
        if p > budget_php * 1.08:
            return -100.0
        score = (p / budget_php) * 20.0
        chip = d["chipset"].lower()

        if is_gaming:
            if any(c in chip for c in ("8s gen 3", "8 gen", "8300", "m2", "a16")):
                score += 45
            elif "870" in chip or "2400" in chip:
                score += 30
            if "120hz" in d["display"].lower() or "144hz" in d["display"].lower():
                score += 15
            if "12gb" in d["memory"].lower():
                score += 15
        elif is_camera:
            if any(b in d["name"].lower() for b in ("iphone", "14t", "s24", "a55")):
                score += 40
            if "ois" in d["camera"].lower() or "leica" in d["camera"].lower():
                score += 20
        elif is_notes:
            if d["type"] == "tablet":
                score += 30
            if "s pen" in d["best_for"].lower() or "ipad" in d["name"].lower() or "pad" in d["name"].lower():
                score += 25
        else:
            if "amoled" in d["display"].lower() or "oled" in d["display"].lower() or "retina" in d["display"].lower():
                score += 15
        return score

    ranked = sorted(pool_devs, key=_score, reverse=True)
    picks = [d for d in ranked if _score(d) > 0][:max_results]
    if not picks:
        under = [d for d in pool_devs if d["price_php"] <= budget_php]
        picks = sorted(under, key=lambda x: x["price_php"], reverse=True)[:max_results] if under else pool_devs[:2]

    cards = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        futs = {pool.submit(pf.fetch_live_mobile_price, d["name"], d["price_php"]): d for d in picks}
        for fut, d in futs.items():
            card = dict(d)
            if live := fut.result():
                card["price_php"] = live["price"]
                card["live_store"] = live["store"]
                card["live_url"] = live["url"]
                card["live_title"] = live["title"]
                card["stores"] = live.get("stores", {})
            card["sources"] = _mobile_sources(d["name"])
            cards.append(card)

    label = "smartphones" if "phone" in dtype else ("tablets" if "tablet" in dtype else "phones & tablets")
    return {
        "title": f"Top {label} for {use_case} (~₱{budget_php // 1000}K)",
        "devices": cards,
    }