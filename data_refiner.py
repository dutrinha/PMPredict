import pandas as pd
from typing import List, Dict, Any
import logging
import asyncio
import json
from datetime import datetime, timedelta, timezone

logger = logging.getLogger("DataRefiner")

class DataRefiner:
    """
    Phase 2: The Refiner (v2.2)
    - Volume Floor: $100k (Whale Safety)
    - Feature: Adds 'Slug' for fast execution.
    """

    def process_events(self, events: List[Dict[str, Any]]) -> pd.DataFrame:
        refined_data = []
        
        now = datetime.now(timezone.utc)
        max_horizon = now + timedelta(days=45)

        for event in events:
            try:
                # 1. MUTUAL EXCLUSIVITY CHECK
                is_neg_risk = event.get("negRisk") or event.get("enableNegRisk")
                if not is_neg_risk: continue

                # 2. DATE FILTER
                end_date_str = event.get("endDate")
                if not end_date_str: continue
                try:
                    event_end = datetime.fromisoformat(end_date_str.replace("Z", "+00:00"))
                    if event_end > max_horizon or event_end < now: continue
                except ValueError: continue
                
                # 3. CALCULATE METRICS
                markets = event.get("markets", [])
                if not markets: continue

                ask_sum = 0.0
                bid_sum = 0.0
                total_volume = 0.0
                valid_prices = True

                for market in markets:
                    # Get Prices (Handle None/Zero)
                    try:
                        p_ask = float(market.get("bestAsk", 0) or 0)
                        p_bid = float(market.get("bestBid", 0) or 0)
                        
                        # FIX: If Ask is missing (0), it means NO SELLERS.
                        # This corresponds to an "Infinite" buy price.
                        # For Market Making (Mint & Sell), this is GOOD (Overpriced).
                        # We set it to 1.0 so Sum > 1.0 triggers "Overpriced" logic.
                        if p_ask == 0: 
                            p_ask = 1.0
                            
                        ask_sum += p_ask
                        bid_sum += p_bid
                        
                        # Volume
                        vol = float(market.get("volume", 0) or market.get("volume24hr", 0) or 0)
                        total_volume += vol
                    except:
                        valid_prices = False
                        break
                
                if not valid_prices: continue

                # 4. STRICT LIQUIDITY GATES (v2.2: $100k Floor)
                if total_volume < 100000: continue
                
                # Spread Filter (Relaxed for Market Making)
                spread = abs(ask_sum - bid_sum)
                if spread > 0.40: continue

                # 5. TAGGING STRATEGY
                tag = "Normal"
                if ask_sum > 1.04 and bid_sum > 0.95:
                    tag = "[MINT & SELL]"
                elif ask_sum < 0.98:
                    tag = "[GHOST?]"

                if tag != "Normal":
                    # Capture Slug for Action
                    slug = event.get("slug", "")
                    
                    refined_data.append({
                        "Event Name": f"🔒 {event.get('title', 'Unknown')}",
                        "Slug": slug,  # <--- NEW FIELD
                        "Total Vol": total_volume,
                        "Ask Sum": ask_sum,
                        "Bid Sum": bid_sum,
                        "Spread": spread, 
                        "Tag": tag
                    })

            except Exception as e:
                logger.debug(f"Error: {e}")
                continue

        df = pd.DataFrame(refined_data)
        if not df.empty:
            # Sort by Volume to prioritize Real Markets over Spam/Illiquid Arbs
            df.sort_values(by="Total Vol", ascending=False, inplace=True)
            
        return df

    async def validate_depth(self, event: Dict, harvester) -> Dict:
        """
        Calculates 'Real Liquidity' with Strict Rate Limiting (Semaphore 1).
        Fixes the [NO LIQ] bug by slowing down requests.
        """
        markets = event.get("markets", [])
        
        # FIX: Reduce Semaphore from 3 to 1 to stop 429 Errors
        sem = asyncio.Semaphore(1)

        async def fetch_with_sem(token_id):
            async with sem:
                # Add 0.5s delay between calls to respect Public API limits
                await asyncio.sleep(0.5) 
                return await harvester.fetch_orderbook(token_id)

        tasks = []
        for m in markets:
            token_id = None
            
            # Robust ID Extraction (Handles Strings & Lists)
            ids = m.get("clobTokenIds", [])
            if isinstance(ids, str):
                try:
                    ids = json.loads(ids)
                except:
                    ids = []
            
            if ids and isinstance(ids, list): 
                token_id = ids[0]

            if not token_id:
                ids = m.get("clob_token_ids", [])
                if isinstance(ids, str):
                    try: ids = json.loads(ids)
                    except: ids = []
                if ids and isinstance(ids, list): 
                    token_id = ids[0]

            if not token_id:
                tokens = m.get("tokens", [])
                if tokens and isinstance(tokens[0], dict):
                    token_id = tokens[0].get("token_id")

            if token_id:
                tasks.append(fetch_with_sem(token_id))
            else:
                return {"max_size": 0, "real_roi": 0.0, "status": "BAD ID"}

        if not tasks:
            return {"max_size": 0, "real_roi": 0.0, "status": "NO ID"}

        # Fetch sequentially
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        orderbooks = []
        for i, res in enumerate(results):
            if isinstance(res, list):
                orderbooks.append(res)
            else:
                orderbooks.append([]) # Failed fetch = Empty Book

        # --- VALIDATION LOGIC ---
        test_sizes = [100, 500, 1000, 2000, 5000, 10000]
        valid_max_size = 0
        valid_roi = 0.0
        
        # Check if books are empty (API blocked us?)
        empty_books = sum(1 for b in orderbooks if not b)
        if empty_books == len(orderbooks):
             # If ALL books are empty, it's definitely a Rate Limit or API Error
            return {"max_size": 0, "real_roi": 0.0, "status": "API ERROR"}

        for size in test_sizes:
            current_weighted_price_sum = 0.0
            possible = True
            
            for book in orderbooks:
                if not book:
                    possible = False
                    break

                remaining = size
                revenue = 0.0
                
                for bid in book:
                    try:
                        p = float(bid.get('price', 0))
                        s = float(bid.get('size', 0))
                        taken = min(remaining, s)
                        revenue += taken * p
                        remaining -= taken
                        if remaining <= 0: break
                    except: continue
                
                if remaining > 1.0: # If we can't fill the order
                    possible = False
                    break
                
                current_weighted_price_sum += (revenue / size)
                
            # Profit Check (NegRisk: Sum of Bids > 1.002)
            if possible and current_weighted_price_sum > 1.002:
                valid_max_size = size
                valid_roi = (current_weighted_price_sum - 1.0) * 100
            else:
                break 
                
        status = "OK"
        if valid_max_size == 0:
            if not possible:
                status = "NO LIQ" # Legitimately empty
            else:
                status = "BAD PRICE" # Liquidity exists, but ROI is negative

        return {"max_size": valid_max_size, "real_roi": valid_roi, "status": status}
