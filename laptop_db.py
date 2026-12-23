"""Curated Philippine laptop catalog, specs matcher, and recommendation engine."""

import re
from urllib.parse import quote_plus
from concurrent.futures import ThreadPoolExecutor
import price_fetcher as pf

LAPTOPS = [
    {
        "name": "Acer Aspire Go 15 (AG15-31P)",
        "brand": "Acer",
        "price_php": 24999,
        "category": "Student & Office",
        "cpu": "Intel Core i3-N305 (8 cores, up to 3.8GHz)",
        "gpu": "Intel UHD Graphics",
        "ram": "8GB LPDDR5",
        "ram_upgradable": "Soldered (8GB Max)",
        "storage": "512GB NVMe PCIe Gen 4 SSD",
        "display": '15.6" FHD (1920x1080) IPS, 60Hz',
        "weight_kg": 1.75,
        "battery_hrs": "Up to 8.5 hrs",
        "best_for": "Basic schoolwork, browsing, docs, and online classes on a strict budget.",
        "pros": ["Very affordable", "Fast NVMe SSD", "Decent 8-core efficiency chip"],
        "cons": ["RAM cannot be upgraded", "Plastic build"],
    },
    {
        "name": "Lenovo IdeaPad Slim 3 15IAH8",
        "brand": "Lenovo",
        "price_php": 33995,
        "category": "Coding & Student",
        "cpu": "Intel Core i5-12450H (8 cores / 12 threads)",
        "gpu": "Intel UHD Graphics",
        "ram": "16GB LPDDR5-4800",
        "ram_upgradable": "Soldered (16GB Max)",
        "storage": "512GB NVMe PCIe Gen 4 SSD",
        "display": '15.6" FHD (1920x1080) IPS 300 nits',
        "weight_kg": 1.62,
        "battery_hrs": "Up to 7 hrs",
        "best_for": "Computer Science students, multi-tab IDEs (VS Code, IntelliJ), and everyday productivity.",
        "pros": ["Powerful 45W H-series Core i5 CPU", "Comes with 16GB RAM out of the box", "Privacy shutter webcam"],
        "cons": ["RAM not upgradable beyond 16GB", "Average battery life under heavy compiling"],
    },
    {
        "name": "Asus Vivobook Go 15 OLED (E1504F)",
        "brand": "Asus",
        "price_php": 36995,
        "category": "Media & Student",
        "cpu": "AMD Ryzen 5 7520U (4 cores / 8 threads)",
        "gpu": "AMD Radeon 610M",
        "ram": "16GB LPDDR5",
        "ram_upgradable": "Soldered",
        "storage": "512GB NVMe PCIe SSD",
        "display": '15.6" FHD (1920x1080) OLED, 100% DCI-P3, 600 nits HDR',
        "weight_kg": 1.63,
        "battery_hrs": "Up to 9 hrs",
        "best_for": "Students who prioritize a gorgeous display for movies, reading, coding, and light creative tasks.",
        "pros": ["Stunning 600-nit OLED display", "16GB RAM included", "180-degree lay-flat hinge"],
        "cons": ["Quad-core CPU is modest for heavy 3D rendering", "No dedicated GPU"],
    },
    {
        "name": "Acer Swift Go 14 OLED (SFG14-72)",
        "brand": "Acer",
        "price_php": 44999,
        "category": "Coding & Productivity",
        "cpu": "Intel Core Ultra 5 125H (14 cores, Meteor Lake AI NPU)",
        "gpu": "Intel Arc Graphics (Integrated)",
        "ram": "16GB LPDDR5X-6400",
        "ram_upgradable": "Soldered",
        "storage": "512GB NVMe PCIe Gen 4 SSD",
        "display": '14" 2.8K (2880x1800) 90Hz OLED, 100% DCI-P3',
        "weight_kg": 1.32,
        "battery_hrs": "Up to 11 hrs",
        "best_for": "Programming, CS projects, AI development, and users wanting a lightweight laptop that lasts all day.",
        "pros": ["Sharp 2.8K 90Hz OLED screen", "Fast Intel Arc integrated graphics", "Lightweight aluminum chassis at 1.32kg"],
        "cons": ["RAM soldered", "Fan can get audible under peak benchmark stress"],
    },
    {
        "name": "Lenovo LOQ 15IAX9 (Gaming)",
        "brand": "Lenovo",
        "price_php": 49995,
        "category": "Budget Gaming & Dev",
        "cpu": "Intel Core i5-12450HX (8 cores / 12 threads)",
        "gpu": "NVIDIA GeForce RTX 3050 6GB GDDR6 (95W TGP)",
        "ram": "16GB (1x16GB) DDR5-4800",
        "ram_upgradable": "Upgradable (1 empty slot, up to 32GB)",
        "storage": "512GB NVMe PCIe Gen 4 SSD",
        "display": '15.6" FHD (1920x1080) 144Hz IPS, 100% sRGB, G-SYNC',
        "weight_kg": 2.38,
        "battery_hrs": "Up to 5 hrs",
        "best_for": "Budget gamers and CS students doing Android Studio, Unity/Unreal 3D dev, and 1080p gaming.",
        "pros": ["Full-power HX processor + 6GB RTX GPU", "Upgradable DDR5 RAM", "100% sRGB color-accurate display"],
        "cons": ["Heavier at 2.38kg", "Typical gaming laptop battery life"],
    },
    {
        "name": "Apple MacBook Air 13\" (M2 Chip)",
        "brand": "Apple",
        "price_php": 54999,
        "category": "Ultraportable & Dev",
        "cpu": "Apple M2 (8-core CPU / 8-core GPU / 16-core NPU)",
        "gpu": "Apple M2 Integrated 8-Core GPU",
        "ram": "16GB Unified Memory",
        "ram_upgradable": "Unified (Not upgradable)",
        "storage": "256GB High-Speed SSD",
        "display": '13.6" Liquid Retina (2560x1664) IPS, 500 nits, True Tone',
        "weight_kg": 1.24,
        "battery_hrs": "Up to 18 hrs",
        "best_for": "Web dev, iOS/Flutter mobile dev, students, and professionals needing all-day silent battery life.",
        "pros": ["Industry-leading 18-hour battery", "Completely silent (fanless design)", "Incredible trackpad & MagSafe charging"],
        "cons": ["Base model has 256GB SSD", "Limited to one external display"],
    },
    {
        "name": "Acer Nitro V 15 (ANV15-51-53DG)",
        "brand": "Acer",
        "price_php": 54999,
        "category": "Mid-Range Gaming",
        "cpu": "Intel Core i5-13420H (8 cores / 12 threads)",
        "gpu": "NVIDIA GeForce RTX 4050 6GB GDDR6 (75W TGP)",
        "ram": "16GB (2x8GB) DDR5-5200",
        "ram_upgradable": "Upgradable (Up to 32GB)",
        "storage": "512GB NVMe PCIe Gen 4 SSD",
        "display": '15.6" FHD (1920x1080) 144Hz IPS',
        "weight_kg": 2.10,
        "battery_hrs": "Up to 5 hrs",
        "best_for": "1080p High-FPS competitive gaming (Valorant, Apex, Warzone) and video rendering with DLSS 3.",
        "pros": ["Modern RTX 4050 GPU with DLSS 3 Frame Gen", "Upgradable dual-channel DDR5 RAM", "Dual-fan cooling"],
        "cons": ["Display is 45% NTSC (functional for gaming, modest for color work)", "Noisy under full gaming load"],
    },
    {
        "name": "Lenovo LOQ 15IRX9 (RTX 4060)",
        "brand": "Lenovo",
        "price_php": 64995,
        "category": "Sweet Spot Gaming & 3D",
        "cpu": "Intel Core i5-13450HX (10 cores / 16 threads)",
        "gpu": "NVIDIA GeForce RTX 4060 8GB GDDR6 (115W TGP)",
        "ram": "16GB (1x16GB) DDR5-4800",
        "ram_upgradable": "Upgradable (1 empty slot, up to 32GB)",
        "storage": "512GB NVMe PCIe Gen 4 SSD",
        "display": '15.6" FHD (1920x1080) 144Hz IPS, 100% sRGB, 300 nits',
        "weight_kg": 2.38,
        "battery_hrs": "Up to 5.5 hrs",
        "best_for": "Heavy 1080p/1440p gaming, DaVinci Resolve/Premiere 4K video editing, and Blender 3D rendering.",
        "pros": ["Full 115W RTX 4060 with 8GB VRAM", "100% sRGB color accuracy", "Rear port layout keeps desk clutter-free"],
        "cons": ["Bulky 230W power brick", "Only 512GB storage included (has 2nd M.2 slot)"],
    },
    {
        "name": "ASUS TUF Gaming A15 (FA507NV)",
        "brand": "Asus",
        "price_php": 67995,
        "category": "Gaming & Big Battery",
        "cpu": "AMD Ryzen 7 7735HS (8 cores / 16 threads)",
        "gpu": "NVIDIA GeForce RTX 4060 8GB GDDR6 (140W Max TGP)",
        "ram": "16GB (2x8GB) DDR5-4800",
        "ram_upgradable": "Upgradable (Up to 32GB)",
        "storage": "512GB NVMe PCIe Gen 4 SSD",
        "display": '15.6" FHD (1920x1080) 144Hz IPS, 100% sRGB, G-SYNC',
        "weight_kg": 2.20,
        "battery_hrs": "Up to 8.5 hrs (90Wh battery)",
        "best_for": "Gamers who also travel or bring their laptop to campus and need decent non-gaming battery life.",
        "pros": ["Massive 90Wh battery lasts ~8 hrs for non-gaming tasks", "Full 140W RTX 4060 GPU", "Military-grade durability"],
        "cons": ["Armoury Crate software can be bloated", "Stock SSD fills up fast"],
    },
    {
        "name": "Apple MacBook Pro 14\" (M3 / M4)",
        "brand": "Apple",
        "price_php": 104990,
        "category": "Pro Creative & Workstation",
        "cpu": "Apple M3/M4 (8-core CPU / 10-core GPU, Hardware Ray Tracing)",
        "gpu": "Apple Integrated 10-Core GPU",
        "ram": "16GB Unified Memory",
        "ram_upgradable": "Unified (Not upgradable)",
        "storage": "512GB High-Speed SSD",
        "display": '14.2" Liquid Retina XDR (3024x1964) 120Hz ProMotion, Mini-LED 1600 nits',
        "weight_kg": 1.55,
        "battery_hrs": "Up to 22 hrs",
        "best_for": "Professional 4K/8K video editors, music producers, iOS engineers, and content creators.",
        "pros": ["Best-in-class Mini-LED HDR display with 120Hz ProMotion", "Unmatched 22-hour battery life", "SD card reader & HDMI built in"],
        "cons": ["High initial cost", "Not suited for Windows-only games"],
    },
]


def _laptop_sources(name: str) -> dict:
    """Builds clean, verified search URLs for top Philippine laptop retailers."""
    clean = name.split("(")[0].strip()
    clean = re.sub(r"\b\d{2}[A-Z0-9-]+\b", "", clean).strip()
    q = quote_plus(clean)
    return {
        "datablitz": f"https://ecommerce.datablitz.com.ph/search?type=product&q={q}",
        "pcexpress": f"https://pcx.com.ph/search?type=product&q={q}",
        "dynaquest": f"https://dynaquestpc.com/search?type=product&q={q}",
    }


def recommend_laptops(budget_php: int, use_case: str = "General", max_results: int = 3) -> dict:
    """Finds the best 2-3 Philippine laptops matched to the user's budget and workflow."""
    budget_php = max(int(budget_php or 45000), 20000)
    use = use_case.lower()
    is_gaming = any(k in use for k in ("gam", "esport", "fps", "valorant", "warzone"))
    is_editing = any(k in use for k in ("edit", "render", "video", "premiere", "resolve", "creative", "media"))
    is_coding = any(k in use for k in ("program", "cod", "dev", "android", "student", "cs ", "school"))
    is_portable = any(k in use for k in ("portable", "light", "travel", "battery", "macbook", "thin"))

    def _score(lap: dict) -> float:
        p = lap["price_php"]
        # Heavy penalty if over budget, but allow up to 6% stretch for much better value
        if p > budget_php * 1.06:
            return -100.0
        score = (p / budget_php) * 20.0  # value utilization

        if is_gaming:
            if "RTX 4060" in lap["gpu"]:
                score += 55
            elif "RTX 4050" in lap["gpu"]:
                score += 42
            elif "RTX 3050" in lap["gpu"]:
                score += 30
            elif "Intel UHD" in lap["gpu"] or "Radeon 610M" in lap["gpu"]:
                score -= 30
            if "144Hz" in lap["display"]:
                score += 15

        elif is_editing:
            if "OLED" in lap["display"] or "Retina" in lap["display"] or "100% sRGB" in lap["display"]:
                score += 35
            if "RTX" in lap["gpu"]:
                score += 30
            if "Apple" in lap["brand"]:
                score += 25
            if "16GB" in lap["ram"]:
                score += 15

        elif is_coding:
            if "16GB" in lap["ram"]:
                score += 30
            if "Upgradable" in lap["ram_upgradable"]:
                score += 15
            if "H" in lap["cpu"] or "HX" in lap["cpu"] or "Ultra" in lap["cpu"] or "Apple" in lap["brand"]:
                score += 20
            if lap["weight_kg"] <= 1.7:
                score += 15

        elif is_portable:
            if lap["weight_kg"] <= 1.4:
                score += 40
            elif lap["weight_kg"] <= 1.7:
                score += 20
            if "18 hrs" in lap["battery_hrs"] or "22 hrs" in lap["battery_hrs"]:
                score += 35
            elif "11 hrs" in lap["battery_hrs"] or "9 hrs" in lap["battery_hrs"]:
                score += 20

        else:  # General
            if "16GB" in lap["ram"]:
                score += 25
            if "OLED" in lap["display"]:
                score += 15

        return score

    ranked = sorted(LAPTOPS, key=_score, reverse=True)
    # Take a few extra picks, since live prices can push some over budget
    picks = [lap for lap in ranked if _score(lap) > 0][:max_results * 2]

    if not picks:
        # Fallback to the closest laptop below budget
        under = [lap for lap in LAPTOPS if lap["price_php"] <= budget_php]
        picks = sorted(under, key=lambda l: l["price_php"], reverse=True)[:max_results] if under else LAPTOPS[:2]

    laptop_cards = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        live_futures = {pool.submit(pf.fetch_live_laptop_price, lap["name"], lap["price_php"]): lap for lap in picks}
        for fut, lap in live_futures.items():
            card = dict(lap)
            live = fut.result()
            if live:
                card["price_php"] = live["price"]
                card["live_store"] = live["store"]
                card["live_url"] = live["url"]
                card["live_title"] = live["title"]
                card["stores"] = live.get("stores", {})
            card["sources"] = _laptop_sources(lap["name"])
            laptop_cards.append(card)

    # Re-check the budget (same 6% stretch) now that live prices are in
    within_budget = [c for c in laptop_cards if c["price_php"] <= budget_php * 1.06]
    laptop_cards = (within_budget or sorted(laptop_cards, key=lambda c: c["price_php"]))[:max_results]

    return {
        "title": f"Top laptops for {use_case} (within ~₱{budget_php // 1000}K)",
        "budget_target": budget_php,
        "use_case": use_case,
        "laptops": laptop_cards,
    }