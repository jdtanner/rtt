#!/usr/bin/env python3
"""
RTT Terminal Display

A terminal-based application to display train departure information
from Real Time Trains for any UK station.

Features:
- Stopping passenger trains with planned/actual times
- Non-stopping (passing) passenger trains
- Freight trains
- Charter/heritage services (highlighted separately)
- Color-coded delay status
- Auto-refresh every 60 seconds

Usage:
    python rtt_display.py [station_code]

Examples:
    python rtt_display.py          # Default: Langley Mill (LGM)
    python rtt_display.py NOT      # Nottingham
    python rtt_display.py SHF      # Sheffield
    python rtt_display.py MAN      # Manchester Piccadilly

Keys:
    Q       - Quit
    R       - Refresh now
    S       - Change station
    F       - Toggle freight display
    ↑/↓     - Scroll
    PgUp/Dn - Scroll page
    Home    - Scroll to top

Author: RTT Terminal Display Project
License: MIT
"""

import sys
import argparse
from datetime import datetime

from config import DEFAULT_STATION_CODE, STATION_CODES


def parse_args():
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(
        description="Display train departures from Real Time Trains",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    %(prog)s              Use default station (Langley Mill) - real-time mode
    %(prog)s NOT          Nottingham - real-time mode
    %(prog)s SHF          Sheffield - real-time mode
    %(prog)s --list       Show common station codes
    %(prog)s --date 2026-01-10         View all trains for a specific date
    %(prog)s NOT --date 2026-01-10     Nottingham on specific date
        """
    )
    
    parser.add_argument(
        "station",
        nargs="?",
        default=DEFAULT_STATION_CODE,
        help=f"Station code (default: {DEFAULT_STATION_CODE})"
    )
    
    parser.add_argument(
        "--list", "-l",
        action="store_true",
        help="List common station codes and exit"
    )
    
    parser.add_argument(
        "--freight", "-f",
        action="store_true",
        help="Start on the freight page instead of passenger"
    )
    
    parser.add_argument(
        "--date", "-d",
        type=str,
        default=None,
        help="View trains for a specific date (YYYY-MM-DD). Shows all trains without time filtering."
    )
    
    return parser.parse_args()


def list_stations():
    """Print common station codes"""
    print("\nCommon Station Codes:")
    print("-" * 40)
    for code, name in sorted(STATION_CODES.items(), key=lambda x: x[1]):
        print(f"  {code}  -  {name}")
    print("\nFor other stations, use the 3-letter CRS code.")
    print("Find codes at: https://www.nationalrail.co.uk/stations/\n")


def main():
    """Main entry point"""
    args = parse_args()
    
    if args.list:
        list_stations()
        return 0
    
    # Import display here to avoid curses import issues on --help
    from display import RTTDisplay
    import curses
    
    # Set initial station
    station_code = args.station.upper()
    
    # Validate date if provided
    target_date = None
    is_realtime = True
    if args.date:
        try:
            # Validate date format
            datetime.strptime(args.date, "%Y-%m-%d")
            target_date = args.date
            is_realtime = False
        except ValueError:
            print(f"Error: Invalid date format '{args.date}'. Use YYYY-MM-DD.", file=sys.stderr)
            return 1
    
    def run_display(stdscr):
        display = RTTDisplay(stdscr)
        display.station_code = station_code
        display.station_name = STATION_CODES.get(station_code, station_code)
        display.current_page = 1 if args.freight else 0
        display.target_date = target_date
        display.is_realtime_mode = is_realtime
        display.run()
    
    try:
        curses.wrapper(run_display)
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f"\nError: {e}", file=sys.stderr)
        return 1
    
    print("\nGoodbye!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
