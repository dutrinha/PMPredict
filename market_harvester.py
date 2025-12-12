import aiohttp
import asyncio
import logging
from typing import List, Dict, Optional, Any
from datetime import datetime

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("MarketHarvester")

class MarketHarvester:
    """
    Phase 1: The Harvester (Async Ingestion)
    Fetches active markets from the Polymarket Gamma API.
    """
    
    BASE_URL = "https://gamma-api.polymarket.com/events"

    def __init__(self):
        self.session = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self.session is None or self.session.closed:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
            }
            self.session = aiohttp.ClientSession(headers=headers)
        return self.session

    async def close(self):
        if self.session:
            await self.session.close()

    async def fetch_events(self, limit: int = 50, tag_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Fetches events from the API.
        
        Args:
            limit: Number of events to fetch.
            tag_id: Optional tag ID to filter events.
            
        Returns:
            A list of dictionary objects representing the events.
        """
        session = await self._get_session()
        
        params = {
            "limit": limit,
            "active": "true",
            "closed": "false",
            "archived": "false",
            "order": "volume24hr", # standard sorting
            "ascending": "false"
        }
        
        if tag_id:
            params["tag_id"] = tag_id

        try:
            async with session.get(self.BASE_URL, params=params) as response:
                if response.status != 200:
                    logger.error(f"Failed to fetch events: HTTP {response.status}")
                    return []
                
                data = await response.json()
                
                # The API usually returns a list or a list inside a key like 'events'.
                # We handle both cases to be robust.
                if isinstance(data, list):
                    return data
                elif isinstance(data, dict):
                    # Sometimes APIs return metadata + data
                    # Check common keys
                    for key in ['events', 'data']:
                        if key in data and isinstance(data[key], list):
                            return data[key]
                    
                    logger.warning("Unexpected JSON structure (dict returned but no clear events list).")
                    return []
                else:
                    logger.error("Unexpected JSON response type.")
                    return []

        except Exception as e:
            logger.error(f"Error fetching active events: {e}")
            return []

    async def fetch_orderbook(self, token_id: str) -> List[Dict[str, Any]]:
        """
        Fetches the FULL orderbook. 
        REMOVED 'side' param to ensure we get Bids (Liquidity to Sell into).
        """
        url = "https://clob.polymarket.com/book"
        params = {"token_id": token_id}  # <--- FIX: Removed side="BUY"
        
        for attempt in range(3): # Try 3 times
            try:
                session = await self._get_session()
                async with session.get(url, params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        bids = data.get("bids", [])
                        if not bids:
                            logger.warning(f"Empty bids for Token ID: {token_id}")
                        # else:
                        #     logger.info(f"Fetched {len(bids)} bids for {token_id}")
                        return bids
                    elif response.status == 429:
                        # Rate Limited! Wait and retry.
                        logger.warning(f"Rate limited on {token_id}, retrying... ({attempt+1}/3)")
                        await asyncio.sleep(1 * (attempt + 1))
                    else:
                        # Other error
                        return []
            except Exception as e:
                logger.warning(f"Error fetching orderbook: {e}")
                await asyncio.sleep(1)
        
        return [] # Failed after 3 attempts

if __name__ == "__main__":
    # Simple test to verify functionality
    async def test():
        harvester = MarketHarvester()
        events = await harvester.fetch_events(limit=5)
        print(f"Fetched {len(events)} events.")
        if events:
            print(f"Sample Event: {events[0].get('title', 'No Title')}")
        await harvester.close()

    try:
        if asyncio.get_event_loop().is_running():
             # If running in a notebook or existing loop
            asyncio.create_task(test())
        else:
            asyncio.run(test())
    except RuntimeError:
        pass
