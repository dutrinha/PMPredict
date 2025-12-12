import asyncio
import aiohttp
import json
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ID_Checker")

async def check_all_ids():
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    async with aiohttp.ClientSession(headers=headers) as session:
        # 1. Fetch Events (Broad search)
        print("Fetching top 1000 events...")
        async with session.get("https://gamma-api.polymarket.com/events?limit=1000&closed=false") as resp:
            events = await resp.json()
        
        # 2. Find Trump Event (High Volume backup)
        target = None
        for e in events:
            if "Trump" in e.get("title", "") and e.get("volume", 0) > 1000000:
                 target = e
                 break
        
        if not target:
            print("Could not find Elon Musk tweets event.")
            return

        print(f"Target: {target.get('title')}")
        print(f"Slug: {target.get('slug')}")
        
        # 3. Check IDs for FIRST Market/Outcome
        markets = target.get("markets", [])
        if not markets:
            print("No markets in event.")
            return
            
        m = markets[1] # Check the SECOND outcome (often more representative if first is "0-19")
        print(f"Outcome: {m.get('question') or m.get('groupItemTitle')}")
        
        raw_ids = m.get("clobTokenIds")
        ids = []
        if isinstance(raw_ids, str):
            ids = json.loads(raw_ids)
        elif isinstance(raw_ids, list):
            ids = raw_ids
            
        print(f"IDs Found: {ids}")
        
        for i, tid in enumerate(ids):
            print(f"\nChecking ID index {i}: {tid}")
            async with session.get(f"https://clob.polymarket.com/book?token_id={tid}") as resp:
                if resp.status != 200:
                    print(f"Status: {resp.status}")
                    continue
                data = await resp.json()
                bids = data.get("bids", [])
                asks = data.get("asks", [])
                print(f"  Bids: {len(bids)}")
                if bids: print(f"  Top Bid: {bids[0]}")
                print(f"  Asks: {len(asks)}")

if __name__ == "__main__":
    asyncio.run(check_all_ids())
