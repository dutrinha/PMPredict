import asyncio
import logging
from market_harvester import MarketHarvester
from data_refiner import DataRefiner

# Configure detailed logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("Reproduce")

async def reproduce():
    harvester = MarketHarvester()
    refiner = DataRefiner()
    
    # 1. Fetch Events
    print("Fetching events...")
    events = await harvester.fetch_events(limit=100)
    
    target_event = None
    for e in events:
        if "Elon" in e.get("title", ""):
            target_event = e
            break
            
    if not target_event:
        print("Target event not found.")
        await harvester.close()
        return

    print(f"Testing Validation for: {target_event.get('title')}")
    print(f"Slug: {target_event.get('slug')}")
    
    # Inspect Markets/Outcomes
    for m in target_event.get("markets", []):
        print(f"\n--- Outcome: {m.get('question') or m.get('groupItemTitle')} ---")
        print(f"clobTokenIds: {m.get('clobTokenIds')}")
        print(f"clob_token_ids: {m.get('clob_token_ids')}")
        print(f"tokens: {m.get('tokens')}")

    # 2. Run Validation
    result = await refiner.validate_depth(target_event, harvester)
    print("\n--- Validation Result ---")
    print(result)
    
    await harvester.close()

if __name__ == "__main__":
    asyncio.run(reproduce())
