import asyncio
import aiohttp
import json

async def fetch_and_inspect():
    url = "https://gamma-api.polymarket.com/events?limit=5&active=true&closed=false"
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            if response.status == 200:
                data = await response.json()
                print(f"Fetched {len(data)} events.")
                for event in data:
                    print(f"Event: {event.get('title')}")
                    print(f"NegRisk: {event.get('negRisk')} | EnableNegRisk: {event.get('enableNegRisk')}")
                    markets = event.get('markets', [])
                    print(f"Markets: {len(markets)}")
                    for m in markets[:2]: # First 2 markets
                        print(f"  Market: {m.get('question')}")
                        print(f"    bestAsk: {m.get('bestAsk')} (Type: {type(m.get('bestAsk'))})")
                        print(f"    bestBid: {m.get('bestBid')} (Type: {type(m.get('bestBid'))})")
                        print(f"    volume: {m.get('volume')} (Type: {type(m.get('volume'))})")
            else:
                print(f"Error: {response.status}")

if __name__ == "__main__":
    asyncio.run(fetch_and_inspect())
