"""Nightly price sync script: fetches live PH store prices and upserts them into Supabase."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import os
import re
import sys
import requests
import mobile_db as mdb

# Force live store lookups instead of reading existing Supabase cache
os.environ["SKIP_SUPABASE_PRICE_CACHE"] = "1"

import hardware_db as hw
import laptop_db as ldb
import price_fetcher as pf


def _sb_headers(key: str) -> dict:
    h = {
        "apikey": key,
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates,return=minimal",
    }
    if key.startswith("eyJ"):
        h["Authorization"] = f"Bearer {key}"
    return h


def main() -> None:
    raw_url = os.getenv("SUPABASE_URL", "").strip()
    key = os.getenv("SUPABASE_KEY", "").strip()
    if not raw_url or not key:
        print("Missing SUPABASE_URL or SUPABASE_KEY environment variables.")
        sys.exit(1)

    url = re.sub(r"/rest/v1/?$", "", raw_url.rstrip("/"))
    now = datetime.now(timezone.utc).isoformat()

    # Collect all PC components
    pc_buckets = {
        "CPU": hw.CPUS, "GPU": hw.GPUS, "MOBO": hw.MOBOS, "RAM": hw.RAMS,
        "SSD": hw.SSDS, "PSU": hw.PSUS, "CASE": hw.CASES,
        "MON": hw.MONITORS, "GEAR": hw.PERIPHS,
    }
    pc_jobs = [
        (cat, item["name"], item["price"])
        for cat, items in pc_buckets.items()
        for item in items
        if item["price"] > 0
    ]

    rows = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        pc_futs = {pool.submit(pf.fetch_live_price, cat, name, price): f"{cat}:{name}" for cat, name, price in pc_jobs}
        lap_futs = {
            pool.submit(pf.fetch_live_laptop_price, lap["name"], lap["price_php"]): pf.laptop_cache_key(lap["name"])
            for lap in ldb.LAPTOPS
        }
        mob_futs = {
            pool.submit(pf.fetch_live_mobile_price, d["name"], d["price_php"]): pf.mobile_cache_key(d["name"])
            for d in mdb.DEVICES
        }

        for fut, ckey in {**pc_futs, **lap_futs, **mob_futs}.items():
            hit = fut.result()
            if hit:
                rows.append({
                    "cache_key": ckey,
                    "store": hit["store"],
                    "price": hit["price"],
                    "url": hit["url"],
                    "title": hit["title"],
                    "stores_json": hit.get("stores", {}),
                    "updated_at": now,
                })

    print(f"Fetched {len(rows)} live prices out of {len(pc_jobs) + len(ldb.LAPTOPS)} items.")

    if rows:
        r = requests.post(
            f"{url}/rest/v1/live_prices?on_conflict=cache_key",
            headers=_sb_headers(key),
            json=rows,
            timeout=20,
        )
        if not r.ok:
            print(f"Supabase upsert failed ({r.status_code}): {r.text[:300]}")
            sys.exit(1)
        print("Successfully synced live prices to Supabase!")

    # Keep Supabase free tier active
    requests.get(f"{url}/rest/v1/conversations?select=id&limit=1", headers=_sb_headers(key), timeout=10)


if __name__ == "__main__":
    main()