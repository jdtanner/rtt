"""
RTT Terminal Display - Configuration
"""
from dataclasses import dataclass, field
from typing import Optional
import curses

# Default station
DEFAULT_STATION_CODE = "LGM"
DEFAULT_STATION_NAME = "Langley Mill"

# Refresh interval in seconds
REFRESH_INTERVAL = 60

# How many hours in the past to show (greyed out)
PAST_HOURS_TO_SHOW = 1

# Base URL for RTT
RTT_BASE_URL = "https://www.realtimetrains.co.uk"

# Charter/Heritage train operators (TOC codes)
CHARTER_OPERATORS = {
    "WC",  # West Coast Railways
    "LS",  # Locomotive Services
    "VT",  # Vintage Trains  
    "NY",  # North Yorkshire Moors
    "SP",  # Swanage Railway
    "SD",  # Steam Dreams
    "RT",  # Railway Touring Company
    "MV",  # Varamis Rail
    "SO",  # RailAdventure
    "DB",  # DB Cargo (sometimes runs steam)
}

# Freight TOC codes
FREIGHT_OPERATORS = {
    "ZZ",  # Generic freight
    "DB",  # DB Cargo
    "FL",  # Freightliner
    "GF",  # GB Railfreight
    "DC",  # DC Rail
    "DR",  # Direct Rail Services
    "LN",  # Colas Rail
    "HN",  # Hanson & Hall
}

# Common UK station codes for quick reference
STATION_CODES = {
    "LGM": "Langley Mill",
    "NOT": "Nottingham",
    "SHF": "Sheffield",
    "MAN": "Manchester Piccadilly",
    "LDS": "Leeds",
    "CHD": "Chesterfield",
    "ALF": "Alfreton",
    "ILN": "Ilkeston",
    "LIV": "Liverpool Lime Street",
    "BHM": "Birmingham New Street",
    "EUS": "London Euston",
    "STP": "London St Pancras",
    "KGX": "London Kings Cross",
}


@dataclass
class ColorScheme:
    """Curses color pair definitions"""
    NORMAL: int = 0
    ON_TIME: int = 1      # Green
    SLIGHT_DELAY: int = 2  # Yellow/Amber
    HEAVY_DELAY: int = 3   # Red
    CANCELLED: int = 4     # Red bold
    PAST: int = 5          # Grey/dim
    NEXT_TRAIN: int = 6    # Cyan
    CHARTER: int = 7       # Magenta
    HEADER: int = 8        # Blue
    FREIGHT: int = 9       # Yellow
    

def init_colors():
    """Initialize curses color pairs"""
    curses.start_color()
    curses.use_default_colors()
    
    # Define color pairs
    curses.init_pair(ColorScheme.ON_TIME, curses.COLOR_GREEN, -1)
    curses.init_pair(ColorScheme.SLIGHT_DELAY, curses.COLOR_YELLOW, -1)
    curses.init_pair(ColorScheme.HEAVY_DELAY, curses.COLOR_RED, -1)
    curses.init_pair(ColorScheme.CANCELLED, curses.COLOR_RED, -1)
    curses.init_pair(ColorScheme.PAST, curses.COLOR_WHITE, -1)  # Will use A_DIM
    curses.init_pair(ColorScheme.NEXT_TRAIN, curses.COLOR_CYAN, -1)
    curses.init_pair(ColorScheme.CHARTER, curses.COLOR_MAGENTA, -1)
    curses.init_pair(ColorScheme.HEADER, curses.COLOR_BLUE, -1)
    curses.init_pair(ColorScheme.FREIGHT, curses.COLOR_YELLOW, -1)
