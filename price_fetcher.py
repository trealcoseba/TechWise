"""Live Philippine PC hardware price fetcher (Bermor Techzone, DynaQuest PC, DataBlitz)."""

from concurrent.futures import ThreadPoolExecutor
from html import unescape
import re
import os
import time
from urllib.parse import quote_plus
import requests

_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
_CACHE: dict[str, tuple[float, dict | None]] = {}
_TTL_SECONDS = 6 * 3600  # Cache live prices for 6 hours

_SB_PRICES: dict[str, dict] = {}
_SB_LOADED_AT: float = 0.0


def laptop_cache_key(name: str) -> str:
    clean = name.split("(")[0].strip()
    clean = re.sub(r"\b\d{2}[A-Z0-9-]+\b", "", clean).strip()
    return f"LAPTOP:{clean}"

def mobile_cache_key(name: str) -> str:
    return f"MOBILE:{name.split('(')[0].strip()}"

def _get_sb_price(cache_key: str) -> dict | None:
    """Checks pre-synced nightly prices from Supabase (1 fast GET cached for 1 hour)."""
    global _SB_PRICES, _SB_LOADED_AT
    if os.getenv("SKIP_SUPABASE_PRICE_CACHE") == "1":
        return None

    now = time.time()
    if now - _SB_LOADED_AT > 3600:
        _SB_LOADED_AT = now
        url = os.getenv("SUPABASE_URL")
        key = os.getenv("SUPABASE_KEY")
        if not url or not key:
            try:
                import streamlit as st
                url = str(st.secrets.get("SUPABASE_URL", "")).strip()
                key = str(st.secrets.get("SUPABASE_KEY", "")).strip()
            except Exception:
                pass
        if url and key:
            clean_url = re.sub(r"/rest/v1/?$", "", url.rstrip("/"))
            headers = {"apikey": key}
            if key.startswith("eyJ"):
                headers["Authorization"] = f"Bearer {key}"
            try:
                r = requests.get(
                    f"{clean_url}/rest/v1/live_prices?select=cache_key,store,price,url,title,stores_json",
                    headers=headers,
                    timeout=5,
                )
                if r.ok:
                    _SB_PRICES = {
                        row["cache_key"]: {
                            "store": row["store"],
                            "price": row["price"],
                            "url": row["url"],
                            "title": row["title"],
                            "stores": row.get("stores_json") or {},
                        }
                        for row in r.json()
                    }
            except Exception:
                pass
    return _SB_PRICES.get(cache_key)

_BAD_WORDS = (
    "cable", "adapter", "bracket", "stand", "mount", "riser", "thermal paste",
    "mousepad", "bag", "sleeve", "laptop", "notebook", "desktop package",
    "system unit", "pre-built", "prebuilt", "voucher", "shipping", "pc build",
)


def _query_spec(key: str, name: str) -> tuple[str, list[str], list[str]]:
    """Returns (search_query, required_tokens, forbidden_tokens) for accurate store matching."""
    low = name.lower()
    if key == "CPU":
        q = name.replace("i5-", "i5 ").replace("i7-", "i7 ")
        model_tok = next((w for w in low.replace("-", " ").split() if re.match(r"^\d{4,5}[a-z0-9]*$", w)), "")
        tokens = [t for t in (("ryzen" if "ryzen" in low else ""), model_tok) if t]
        forbid = []
        if "5600g" not in low and "5600" in low:
            forbid.extend(["5600g", "5600x", "5600gt"])
        if "7600x" not in low and "7600" in low:
            forbid.append("7600x")
        return q, tokens, forbid

    if key == "GPU":
        q = re.sub(r"\b(NVIDIA|AMD Radeon|\d+GB)\b", "", name, flags=re.I).strip()
        core = [w for w in q.lower().split() if w in ("rtx", "rx", "4060", "4070", "4080", "6600", "7700", "super", "ti", "xt")]
        forbid = []
        if "ti" not in low:
            forbid.append(" ti")
        if "super" not in low:
            forbid.append("super")
        return q, core or q.lower().split()[:2], forbid

    if key == "MOBO":
        if "a520m" in low:
            return "MSI A520M-A PRO", ["a520m"], []
        if "pro-vdh" in low:
            return "MSI B550M PRO-VDH", ["b550m", "pro-vdh"], []
        if "ds3h" in low:
            return "Gigabyte B760M DS3H", ["b760m", "ds3h"], ["ddr5"]
        if "b650m gaming" in low:
            return "MSI B650M GAMING WIFI", ["b650m", "gaming"], []
        if "b650-plus" in low:
            return "ASUS TUF B650-PLUS", ["b650-plus"], []
        return name, low.split()[:2], []

    if key == "RAM":
        ddr = "DDR5" if "ddr5" in low else "DDR4"
        gb = "32GB" if "32gb" in low else "16GB"
        spd = "6000" if "6000" in low else ("5200" if "5200" in low else "3200")
        return f"{ddr} {gb} {spd}", [gb.lower(), ddr.lower()], ["sodimm", "so-dimm"]

    if key == "SSD":
        cap = "2TB" if "2tb" in low else ("1TB" if "1tb" in low else "500GB")
        return f"{cap} NVMe PCIe", [cap.lower(), "nvme"], ["enclosure", "heatsink only"]

    if key == "PSU":
        watt = next((w for w in low.split() if w.endswith("w")), "650w").upper()
        rating = "Gold" if "gold" in low else "Bronze"
        return f"{watt} {rating} Power", [watt.lower()], ["sfx"]

    if key == "CASE":
        return name, low.split()[:2], []

    if key == "MON":
        if "4k" in low:
            return '27" 4K IPS monitor', ["4k", "monitor"], []
        if "1440p" in low:
            return '27" 1440p 165Hz IPS monitor', ["1440p"], []
        if "180hz" in low or "165hz" in low:
            return '24" 1080p 180Hz IPS monitor', ["1080p"], []
        return '24" 1080p 100Hz IPS monitor', ["100hz"], []

    if key == "GEAR":
        if "wireless" in low:
            return "wireless mechanical keyboard", ["wireless", "keyboard"], []
        if "mechanical" in low:
            return "mechanical gaming keyboard", ["mechanical", "keyboard"], []
        return "keyboard mouse combo", ["keyboard", "mouse"], []

    return name, low.split()[:2], []


def _is_valid(title: str, price: float, key: str, tokens: list[str], forbid: list[str], baseline: int) -> bool:
    if price <= 0 or baseline <= 0:
        return False
    if not (baseline * 0.60 <= price <= baseline * 1.50):
        return False
    low = title.lower()
    if any(b in low for b in _BAD_WORDS) or any(f in low for f in forbid):
        return False
    if key == "GPU" and any(x in low for x in ("motherboard", "ryzen", "core i", "power supply", "psu", "monitor")):
        return False
    if key == "CPU" and any(x in low for x in ("motherboard", "b550", "b650", "b760", "a520", "rtx ")):
        return False
    if key == "MOBO" and any(x in low for x in ("ryzen ", "core i", "rtx ")):
        return False
    return all(t in low for t in tokens)


def _check_bermor(q: str, key: str, tokens: list[str], forbid: list[str], baseline: int) -> dict | None:
    try:
        r = requests.get(
            f"https://bermorzone.com.ph/wp-json/wc/store/v1/products?search={quote_plus(q)}&per_page=8",
            headers=_HEADERS,
            timeout=2.5,
        )
        if not r.ok:
            return None
        matches = []
        for p in r.json():
            if not p.get("is_in_stock", True):
                continue
            title = unescape(p.get("name", ""))
            prices = p.get("prices", {})
            minor = int(prices.get("currency_minor_unit", 2))
            raw_price = float(prices.get("price", 0)) / (10 ** minor)
            if _is_valid(title, raw_price, key, tokens, forbid, baseline):
                matches.append({"store": "Bermor", "price": round(raw_price), "title": title, "url": p.get("permalink", "")})
        return min(matches, key=lambda m: m["price"]) if matches else None
    except Exception:
        return None


def _check_shopify(store: str, base_url: str, q: str, key: str, tokens: list[str], forbid: list[str], baseline: int) -> dict | None:
    try:
        r = requests.get(
            f"{base_url}/search/suggest.json?q={quote_plus(q)}&resources[type]=product&resources[limit]=8",
            headers=_HEADERS,
            timeout=2.5,
        )
        if not r.ok:
            return None
        products = r.json().get("resources", {}).get("results", {}).get("products", [])
        matches = []
        for p in products:
            if not p.get("available", True):
                continue
            title = unescape(p.get("title", ""))
            price = float(re.sub(r"[^\d.]", "", str(p.get("price", "0"))) or 0)
            url = p.get("url", "")
            full_url = f"{base_url}{url}" if url.startswith("/") else url
            if _is_valid(title, price, key, tokens, forbid, baseline):
                matches.append({"store": store, "price": round(price), "title": title, "url": full_url})
        return min(matches, key=lambda m: m["price"]) if matches else None
    except Exception:
        return None


def fetch_live_price(key: str, name: str, baseline: int) -> dict | None:
    """Queries Bermor, DynaQuest, and DataBlitz in parallel and returns best price + all per-store hits."""
    if baseline <= 0:
        return None
    cache_key = f"{key}:{name}"
    now = time.time()
    if cache_key in _CACHE:
        ts, cached = _CACHE[cache_key]
        if now - ts < _TTL_SECONDS:
            return cached

    q, tokens, forbid = _query_spec(key, name)
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [
            pool.submit(_check_bermor, q, key, tokens, forbid, baseline),
            pool.submit(_check_shopify, "DynaQuest", "https://dynaquestpc.com", q, key, tokens, forbid, baseline),
            pool.submit(_check_shopify, "DataBlitz", "https://ecommerce.datablitz.com.ph", q, key, tokens, forbid, baseline),
        ]
        hits = [res for f in futures if (res := f.result()) is not None]

    if not hits:
        _CACHE[cache_key] = (now, None)
        return None

    if sb_hit := _get_sb_price(cache_key):
        _CACHE[cache_key] = (now, sb_hit)
        return sb_hit

    best = min(hits, key=lambda h: h["price"])
    result = {
        "store": best["store"],
        "price": best["price"],
        "url": best["url"],
        "title": best["title"],
        "stores": {h["store"]: h for h in hits},
    }
    _CACHE[cache_key] = (now, result)
    return result


def fetch_prices_for_parts(parts: list[tuple[str, str, str, int]]) -> dict[str, dict]:
    """Concurrently fetches live prices for a list of (key, name, why, baseline_price) parts."""
    results: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=9) as pool:
        future_map = {pool.submit(fetch_live_price, k, name, price): (k, name) for k, name, _, price in parts if price > 0}
        for fut, (k, name) in future_map.items():
            if hit := fut.result():
                results[f"{k}:{name}"] = hit
    return results


def search_any_products(query: str, limit: int = 5) -> list[dict]:
    """Searches Bermor, DynaQuest, and DataBlitz for any general product or brand query."""
    q = quote_plus(query)

    def _bermor() -> list[dict]:
        try:
            r = requests.get(
                f"https://bermorzone.com.ph/wp-json/wc/store/v1/products?search={q}&per_page={limit}",
                headers=_HEADERS,
                timeout=2.5,
            )
            if not r.ok:
                return []
            out = []
            for p in r.json():
                prices = p.get("prices", {})
                minor = int(prices.get("currency_minor_unit", 2))
                raw = float(prices.get("price", 0)) / (10 ** minor)
                if raw > 0:
                    out.append({"store": "Bermor", "title": unescape(p.get("name", "")),
                                "price": round(raw), "url": p.get("permalink", "")})
            return out
        except Exception:
            return []

    def _shopify(store: str, base: str) -> list[dict]:
        try:
            r = requests.get(
                f"{base}/search/suggest.json?q={q}&resources[type]=product&resources[limit]={limit}",
                headers=_HEADERS,
                timeout=2.5,
            )
            if not r.ok:
                return []
            prods = r.json().get("resources", {}).get("results", {}).get("products", [])
            out = []
            for p in prods:
                price = float(re.sub(r"[^\d.]", "", str(p.get("price", "0"))) or 0)
                url = p.get("url", "")
                if price > 0:
                    out.append({"store": store, "title": unescape(p.get("title", "")),
                                "price": round(price), "url": f"{base}{url}" if url.startswith("/") else url})
            return out
        except Exception:
            return []

    with ThreadPoolExecutor(max_workers=3) as pool:
        f1 = pool.submit(_bermor)
        f2 = pool.submit(_shopify, "DynaQuest", "https://dynaquestpc.com")
        f3 = pool.submit(_shopify, "DataBlitz", "https://ecommerce.datablitz.com.ph")
        combined = f1.result() + f2.result() + f3.result()

    return combined[: limit * 3]

def fetch_live_laptop_price(name: str, baseline: int) -> dict | None:
    """Queries DataBlitz, PC Express, and DynaQuest in parallel for the exact live laptop price."""
    clean = name.split("(")[0].strip()
    clean = re.sub(r"\b\d{2}[A-Z0-9-]+\b", "", clean).strip()
    cache_key = laptop_cache_key(name)
    now = time.time()
    if cache_key in _CACHE:
        ts, cached = _CACHE[cache_key]
        if now - ts < _TTL_SECONDS:
            return cached
    if sb_hit := _get_sb_price(cache_key):
        _CACHE[cache_key] = (now, sb_hit)
        return sb_hit

    # Required model tokens (e.g., ["ideapad", "slim"] or ["nitro", "v"])
    tokens = [w for w in clean.lower().split() if w not in ("laptop", "notebook", "oled", "gaming", "pro", "air")][:2]

    def _check(store: str, base_url: str) -> dict | None:
        try:
            r = requests.get(
                f"{base_url}/search/suggest.json?q={quote_plus(clean)}&resources[type]=product&resources[limit]=6",
                headers=_HEADERS,
                timeout=2.5,
            )
            if not r.ok:
                return None
            prods = r.json().get("resources", {}).get("results", {}).get("products", [])
            matches = []
            for p in prods:
                if not p.get("available", True):
                    continue
                title = unescape(p.get("title", ""))
                low_title = title.lower()
                price = float(re.sub(r"[^\d.]", "", str(p.get("price", "0"))) or 0)
                if not (baseline * 0.70 <= price <= baseline * 1.35):
                    continue
                if any(b in low_title for b in ("bag", "sleeve", "backpack", "adapter", "charger", "mouse", "case")):
                    continue
                if all(t in low_title for t in tokens):
                    url = p.get("url", "")
                    full_url = f"{base_url}{url}" if url.startswith("/") else url
                    matches.append({"store": store, "price": round(price), "title": title, "url": full_url})
            return min(matches, key=lambda m: m["price"]) if matches else None
        except Exception:
            return None

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [
            pool.submit(_check, "DataBlitz", "https://ecommerce.datablitz.com.ph"),
            pool.submit(_check, "PC Express", "https://pcx.com.ph"),
            pool.submit(_check, "DynaQuest", "https://dynaquestpc.com"),
        ]
        hits = [res for f in futures if (res := f.result()) is not None]

    if not hits:
        _CACHE[cache_key] = (now, None)
        return None

    best = min(hits, key=lambda h: h["price"])
    result = {
        "store": best["store"],
        "price": best["price"],
        "url": best["url"],
        "title": best["title"],
        "stores": {h["store"]: h for h in hits},
    }
    _CACHE[cache_key] = (now, result)
    return result

def fetch_live_mobile_price(name: str, baseline: int) -> dict | None:
    """Queries Supabase live cache, DataBlitz, and Kimstore for live PH smartphone/tablet prices."""
    clean = name.split("(")[0].strip()
    cache_key = mobile_cache_key(name)
    now = time.time()
    if cache_key in _CACHE:
        ts, cached = _CACHE[cache_key]
        if now - ts < _TTL_SECONDS:
            return cached
    if sb_hit := _get_sb_price(cache_key):
        _CACHE[cache_key] = (now, sb_hit)
        return sb_hit

    tokens = [w for w in clean.lower().split() if w not in ("5g", "wi-fi", "gen", "apple", "samsung")][:2]

    def _check(store: str, base_url: str) -> dict | None:
        try:
            r = requests.get(
                f"{base_url}/search/suggest.json?q={quote_plus(clean)}&resources[type]=product&resources[limit]=6",
                headers=_HEADERS,
                timeout=2.5,
            )
            if not r.ok:
                return None
            prods = r.json().get("resources", {}).get("results", {}).get("products", [])
            matches = []
            for p in prods:
                if not p.get("available", True):
                    continue
                title = unescape(p.get("title", ""))
                low_t = title.lower()
                price = float(re.sub(r"[^\d.]", "", str(p.get("price", "0"))) or 0)
                if not (baseline * 0.65 <= price <= baseline * 1.40):
                    continue
                if any(b in low_t for b in ("case", "cover", "tempered", "glass", "charger", "cable", "pencil", "keyboard", "strap", "folio")):
                    continue
                if all(t in low_t for t in tokens):
                    url = p.get("url", "")
                    matches.append({"store": store, "price": round(price), "title": title,
                                    "url": f"{base_url}{url}" if url.startswith("/") else url})
            return min(matches, key=lambda m: m["price"]) if matches else None
        except Exception:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_check, "DataBlitz", "https://ecommerce.datablitz.com.ph")
        f2 = pool.submit(_check, "Kimstore", "https://kimstore.com")
        hits = [res for f in (f1, f2) if (res := f.result()) is not None]

    if not hits:
        _CACHE[cache_key] = (now, None)
        return None

    best = min(hits, key=lambda h: h["price"])
    result = {"store": best["store"], "price": best["price"], "url": best["url"],
              "title": best["title"], "stores": {h["store"]: h for h in hits}}
    _CACHE[cache_key] = (now, result)
    return result