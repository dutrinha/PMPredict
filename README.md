# PolyRadar v3.0: Liquidity Engine

## Overview
PolyRadar is a specialized Market Making & Arbitrage tool for Polymarket. It is designed to identify "Negative Risk" (NegRisk) opportunities where the sum of prices for a set of mutually exclusive outcomes exceeds $1.00, allowing for risk-free profit via "Mint & Sell" strategies.

## Core Features
1. **Actionable NegRisk Detection**: Scans for "Mint & Sell" opportunities where `Σ(Bids) > $1.00`.
2. **Liquidity Engine**: Validates TRUE liquidity by simulating trades against the CLOB (Central Limit Order Book) to account for slippage.
3. **Execution Speed**: Provides clickable "Slug" links to instantly open markets in the browser.
4. **Safety Gates**:
   - **Whale Filter**: Ignores markets with < $100k volume.
   - **Spread Filter**: Ignores tight markets (< 0.40 spread) unsuitable for market making.
   - **Profit Buffer**: Requires `Real ROI > 0.2%` (after fees) to flag.

## Architecture
The project is modularized into three components:

### 1. Market Harvester (`market_harvester.py`)
- **Role**: Data Ingestion.
- **Source**: Polymarket Gamma API (Events) & CLOB API (Orderbooks).
- **Features**:
  - Smart Rate Limiting (Exponential Backoff for 429s).
  - Robust Connection Handling (aiohttp).
  - Fetching Full Orderbooks (Bids & Asks).

### 2. Data Refiner (`data_refiner.py`)
- **Role**: Logic & Validation.
- **Process**:
  - Filters for NegRisk, Date, and Volume.
  - **Liquidity Check**: "Deep Pass" validation on top candidates.
  - **Concurrency Control**: UDP `Semaphore(1)` to throttle API calls (1 per 0.3s) to prevent bans.
  - **Simulation**: Calculates "Max Trade Size" and "Real ROI" by walking the orderbook.

### 3. Dashboard (`dashboard.py`)
- **Role**: User Interface.
- **Tech**: Rich TUI.
- **Display**:
  - Live refreshing table.
  - **Tags**:
    - `[MINT & SELL]`: Actionable opportunity.
    - `[THIN/RISK]`: Spread is tight or Max Size < $100.
    - `[API ERROR]`: Data fetch failed.
    - `[BAD PRICE]`: Liquidity exists but is unprofitable.
    - `[NO LIQ]`: Orderbook is empty.

## Usage
Run the dashboard to start scanning:
```powershell
python dashboard.py
```

## Strategy
1. **Identify**: Tool finds `Bid(Yes) + Bid(No) > 1.02`.
2. **Verify**: Tool checks depth. If `Bid(Yes)` has $10k and `Bid(No)` has $500, Max Size is $500.
3. **Action**: User clicks slug, Mints shares for $1.00, and Sells into bids for profit.
