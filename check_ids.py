import asyncio
import aiohttp
import json
import asyncio
import aiohttp
import json

async def check_ids():
    # tid = "45806629722370160795435609491950921926424998847899982656316176190479156221288"
    # print(f"Checking Hardcoded ID: {tid}")
    
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    async with aiohttp.ClientSession(headers=headers) as session:
        # Direct Slug Fetch
        slug = "elon-musk-of-tweets-december-9-december-13"
        print(f"Directly fetching slug: {slug}")
        async with session.get(f"https://gamma-api.polymarket.com/events?slug={slug}") as resp:
            if resp.status != 200:
                print(f"Direct fetch failed: {resp.status}")
                return
            events = await resp.json()
            if not events:
                print("Direct fetch returned empty list.")
                return
            target = events[0]

        print(f"Checking Event: {target.get('title')}")
        print(f"Slug: {target.get('slug')}")

        # Now use the found event's ID to get the book
        event_id = target.get("id")
        if not event_id:
            print("Event ID not found for the target event. Exiting.")
            return

        async with session.get(f"https://clob.polymarket.com/book?token_id={event_id}") as resp:
            data = await resp.json()
            bids = data.get("bids", [])
            print(f"  Status: {resp.status}")
            print(f"  Bids: {len(bids)}")
            if bids:
                print(f"  Top Bid: {bids[0]}")

if __name__ == "__main__":
    asyncio.run(check_ids())
