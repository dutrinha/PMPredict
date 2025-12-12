import asyncio
import pandas as pd
import time
from datetime import datetime
from rich.live import Live
from rich.table import Table
from rich.layout import Layout
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich import box

from market_harvester import MarketHarvester
from data_refiner import DataRefiner

console = Console()

class Dashboard:
    """
    Phase 3: The Radar (Visual TUI)
    Displays real-time market data using Rich.
    """
    def __init__(self):
        self.harvester = MarketHarvester()
        self.refiner = DataRefiner()
        self.refresh_rate = 2 # seconds
        self.is_running = True

    def generate_table(self, df) -> Table:
        table = Table(title="PolyRadar v3.0: Liquidity Engine", box=box.ROUNDED, expand=True)

        table.add_column("Event Name", justify="left", style="cyan", no_wrap=True)
        table.add_column("Slug (Link)", justify="left", style="blue")
        table.add_column("Max Size", justify="right", style="bold yellow")
        table.add_column("Real ROI", justify="right", style="bold green")
        table.add_column("Ask Sum", justify="right")
        table.add_column("Volume", justify="right", style="magenta")
        table.add_column("Action", justify="center")

        if df.empty:
            return table

        target_tags = ['[MINT & SELL]', '[THIN/RISK]', '[API ERROR]', '[DUST]', '[BAD PRICE]', '[NO LIQ]']
        opportunities = df[df['Tag'].isin(target_tags)]
        
        if opportunities.empty:
            opportunities = df[df['Tag'] == '[GHOST?]']

        for _, row in opportunities.head(20).iterrows():
            tag = row['Tag']
            
            # Dynamic Styling
            style_tag = "dim white"
            if tag == "[MINT & SELL]": style_tag = "black on green bold"
            elif tag in ["[THIN/RISK]", "[DUST]", "[NO LIQ]"]: style_tag = "yellow bold"
            elif tag == "[BAD PRICE]": style_tag = "red"
            elif tag == "[API ERROR]": style_tag = "bold red"

            slug = row['Slug']
            url = f"https://polymarket.com/event/{slug}"
            slug_display = f"[link={url}]{slug[:20]}...[/link]"
            
            # Handle new columns safely
            max_size = row.get('Max Size')
            if pd.notna(max_size):
                max_size_str = f"${max_size:,.0f}"
            else:
                max_size_str = "-"
                
            real_roi = row.get('Real ROI')
            if pd.notna(real_roi):
                 if isinstance(real_roi, (float, int)):
                     real_roi_str = f"{real_roi:.2f}%"
                 else:
                     real_roi_str = str(real_roi)
            else:
                real_roi_str = "-"

            table.add_row(
                f"{row['Event Name'][:35]}...", 
                slug_display,
                max_size_str,
                real_roi_str,
                f"{row['Ask Sum']:.4f}",
                f"${row['Total Vol']:,.0f}", # Show Volume
                Text(tag, style=style_tag)
            )
            
        return table

    def generate_header(self, latency: float, event_count: int) -> Panel:
        """Generates the header with status info."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        status_color = "green" if latency < 1.0 else "yellow"
        
        content = f"[bold]PolyRadar Active[/bold] | Time: {timestamp} | API Latency: [{status_color}]{latency:.2f}s[/{status_color}] | Markets Scanned: {event_count}"
        return Panel(content, style="white on blue", box=box.HEAVY)

    async def run_loop(self):
        """Main loop."""
        
        layout = Layout()
        layout.split_column(
            Layout(name="header", size=3),
            Layout(name="body")
        )

        with Live(layout, refresh_per_second=4, screen=True) as live:
            while self.is_running:
                start_time = time.time()
                
                # Phase 1: Harvest
                # Increased limit to find more potential dislocations deeply hidden in the list
                # Scan 300 markets to find rare opportunities
                events = await self.harvester.fetch_events(limit=300) 
                fetch_time = time.time() - start_time
                
                # Phase 2: Refine
                df = self.refiner.process_events(events)
                
                # Phase 2.5: Liquidity Check (Deep Pass)
                if not df.empty and 'Tag' in df.columns:
                    # Filter for candidates
                    candidates = df[df['Tag'] == '[MINT & SELL]'].head(15)
                
                    if not candidates.empty:
                        for index, row in candidates.iterrows():
                            # Find raw event
                            raw_event = next((e for e in events if e.get('slug') == row['Slug']), None)
                            
                            if raw_event:
                                depth_data = await self.refiner.validate_depth(raw_event, self.harvester)
                                
                                # Update DataFrame
                                df.at[index, 'Max Size'] = depth_data['max_size']
                                df.at[index, 'Real ROI'] = f"{depth_data['real_roi']:.2f}%"
                                
                                # Tag Logic
                                if depth_data.get("error"):
                                    df.at[index, 'Tag'] = "[API ERROR]"
                                elif depth_data['max_size'] < 100:
                                    status = depth_data.get('status', 'RISK')
                                    if status == "BAD PRICE":
                                        df.at[index, 'Tag'] = "[BAD PRICE]"
                                    elif status == "NO LIQ":
                                        df.at[index, 'Tag'] = "[NO LIQ]"
                                    elif status in ["API ERROR", "BAD ID", "NO ID"]:
                                        df.at[index, 'Tag'] = "[API ERROR]"
                                    else:
                                        df.at[index, 'Tag'] = "[THIN/RISK]"

                # Phase 3: Update Visuals
                header = self.generate_header(latency=fetch_time, event_count=len(events))
                table = self.generate_table(df)
                
                layout["header"].update(header)
                layout["body"].update(table)
                
                # Wait for next cycle
                process_duration = time.time() - start_time
                sleep_duration = max(0, self.refresh_rate - process_duration)
                
                await asyncio.sleep(sleep_duration)

        await self.harvester.close()

if __name__ == "__main__":
    dashboard = Dashboard()
    try:
        asyncio.run(dashboard.run_loop())
    except KeyboardInterrupt:
        print("Dashboard stopped by user.")
