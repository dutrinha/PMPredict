import asyncio
import aiohttp
import logging

# Configure Logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("DebugCLOB")

async def debug_clob():
    # 1. KNOWN GOOD TOKEN ID (Elon Musk Tweets Event)
    # We need to find a valid Token ID to test. 
    # Let's first fetch the event to get a fresh ID.
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }

    async with aiohttp.ClientSession(headers=headers) as session:
        # A. Fetch Event Metadata
        logger.info("Fetching Event Metadata...")
        gamma_url = "https://gamma-api.polymarket.com/events"
        params = {"limit": 10, "closed": "false"}
        
        token_id = None
        
        async with session.get(gamma_url, params=params) as resp:
            if resp.status != 200:
                logger.error(f"Gamma API Failed: {resp.status}")
                return
            events = await resp.json()
            
            # Find a high volume event
            for e in events:
                if e.get("volume", 0) > 100000:
                    logger.info(f"Target Event: {e.get('title')}")
                    # Extract ID
                    markets = e.get("markets", [])
                    if markets:
                        m = markets[0]
                        # Print all ID sources
                        logger.info(f"clobTokenIds: {m.get('clobTokenIds')}")
                        logger.info(f"clob_token_ids: {m.get('clob_token_ids')}")
                        
                        # Set Target
                        ids = m.get("clobTokenIds")
                        if ids: token_id = ids[0]
                        break
        
        if not token_id:
            logger.error("Could not find a valid Token ID to test.")
            return

        # B. Test CLOB API
        logger.info(f"Testing CLOB API for Token ID: {token_id}")
        clob_url = "https://clob.polymarket.com/book"
        # Test 1: Full Book (No side)
        clob_params = {"token_id": token_id}
        
        async with session.get(clob_url, params=clob_params) as resp:
            logger.info(f"Status Code: {resp.status}")
            logger.info(f"Headers: {resp.headers}")
            text = await resp.text()
            logger.info(f"Raw Body Snippet: {text[:500]}") # First 500 chars

            if resp.status == 200:
                data = await resp.json()
                bids = data.get("bids", [])
                asks = data.get("asks", [])
                logger.info(f"Found {len(bids)} Bids and {len(asks)} Asks")
                if bids:
                    logger.info(f"Top Bid: {bids[0]}")

if __name__ == "__main__":
    asyncio.run(debug_clob())
