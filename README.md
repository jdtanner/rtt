# RTT Terminal Display

A terminal-based Python application that displays real-time train departure information from [Real Time Trains](https://www.realtimetrains.co.uk/) for any UK railway station.

![Python](https://img.shields.io/badge/python-3.8+-blue.svg)
![Platform](https://img.shields.io/badge/platform-linux%20%7C%20macos-lightgrey.svg)

## Features

- **Two-Page Layout**:
  - **Page 1 (Passenger)**: Stopping trains, non-stopping trains, and charter/heritage services
  - **Page 2 (Freight)**: All freight movements
- **Real-Time Mode** (default):
  - Shows trains within time window: 1 hour past, 2 hours future
  - Trains that have passed are greyed out
  - Charter/Heritage shows today AND tomorrow
- **Date Mode** (`--date`):
  - View all trains for any date
  - No time filtering - see the full day's timetable
- **Colour-Coded Status**:
  - 🟢 Green: On time / early
  - 🟡 Yellow: 1-5 minutes late
  - 🔴 Red: 6+ minutes late or cancelled
  - ⚪ Grey/Dim: Trains that have passed
  - 🔵 Cyan/Bold: Next train indicator (►)
  - 🟣 Magenta: Charter/heritage services
- **Auto-refresh**: Updates every 60 seconds (flicker-free)
- **Station Selection**: Change station on-the-fly

## Installation

### Requirements

- Python 3.8 or later
- `curses` library (included with Python on Linux/macOS)
- Internet connection for fetching RTT data

### Setup

```bash
cd rtt_terminal

# No external dependencies required!
python3 rtt_display.py
```

## Usage

### Real-Time Mode (default)

```bash
python3 rtt_display.py              # Langley Mill
python3 rtt_display.py NOT          # Nottingham
python3 rtt_display.py SHF          # Sheffield
python3 rtt_display.py --freight    # Start on freight page
```

### Date Mode (view any date)

```bash
python3 rtt_display.py --date 2026-01-10           # Langley Mill on specific date
python3 rtt_display.py NOT --date 2026-01-10       # Nottingham on specific date
python3 rtt_display.py NOT -d 2026-01-10           # Short form
```

### Other Options

```bash
python3 rtt_display.py --list       # List common station codes
python3 rtt_display.py --help       # Full help
```

### Keyboard Controls

| Key | Action |
|-----|--------|
| `Q` | Quit application |
| `R` | Force refresh now |
| `S` | Change station (enter 3-letter CRS code) |
| `F` | Toggle between Passenger and Freight pages |
| `↑` / `↓` | Scroll up/down |
| `PgUp` / `PgDn` | Scroll by page |
| `Home` | Scroll to top |
| `Esc` | Cancel station input |

### Screen Layout

```
═══════════════════════════════════════════════════════════════════════════════
  Langley Mill [LGM] - PASSENGER                            Updated: 14:28:46
═══════════════════════════════════════════════════════════════════════════════
───────────────────────────────────────────────────────────────────────────────
  STOPPING PASSENGER
  Schd  Expd  Plt Destination            Origin                 Status
  1336  1335¾ 1   Leeds                  Nottingham             On time (1Y18)
  1340  1342  2   Nottingham             Leeds                  2 mins late (1Y17)
► 1436  1436  1   Leeds                  Nottingham             On time (1Y20)
  1440  1440  2   Nottingham             Leeds                  On time (1Y19)
───────────────────────────────────────────────────────────────────────────────
  NON-STOPPING PASSENGER
  Schd  Expd  Plt Destination            Origin                 Status
► 1500½ 1500  1   Liverpool Lime Street  Norwich                Pass On time (1R72)
  1512½ 1520  2   Nottingham             Liverpool Lime Street  Pass 8 mins late (1L12)
───────────────────────────────────────────────────────────────────────────────
  CHARTER / HERITAGE (today)
  Schd  Expd  Plt Destination            Origin                 Status
  (none today)
───────────────────────────────────────────────────────────────────────────────
  CHARTER / HERITAGE (tomorrow)
  Schd  Expd  Plt Destination            Origin                 Status
  1045  -     2   Scarborough            London Kings Cross     No report (1Z45)
───────────────────────────────────────────────────────────────────────────────
  [Q]uit  [R]efresh  [S]tation  [F] Freight  [↑↓] Scroll         Refresh: 45s
```

## Column Meanings

| Column | Meaning |
|--------|---------|
| Schd | Scheduled departure time |
| Expd | Expected/Actual departure time (`-` = no report, `(Q)` = runs as required, `CANX` = cancelled) |
| Plt | Platform number |
| Destination | Where the train is going |
| Origin | Where the train started from |
| Status | Delay status and headcode |

## Charter/Heritage Detection

Charter trains are identified by known charter operator codes:
- **LS** - Locomotive Services
- **WC** - West Coast Railways  
- **VT** - Vintage Trains
- **NY** - North Yorkshire Moors Railway
- **SP** - Swanage Railway
- And others

Note: Light engine moves (0Z headcodes) with freight operator "ZZ" are correctly classified as freight, not charter.

## Common Station Codes

| Code | Station |
|------|---------|
| LGM | Langley Mill |
| NOT | Nottingham |
| SHF | Sheffield |
| MAN | Manchester Piccadilly |
| LDS | Leeds |
| CHD | Chesterfield |
| ALF | Alfreton |
| ILN | Ilkeston |
| LIV | Liverpool Lime Street |
| BHM | Birmingham New Street |
| EUS | London Euston |
| STP | London St Pancras |

Find more codes at [National Rail](https://www.nationalrail.co.uk/stations/).

## File Structure

```
rtt_terminal/
├── rtt_display.py    # Main entry point
├── config.py         # Configuration and constants
├── models.py         # Data classes
├── scraper.py        # HTML parsing
├── display.py        # Curses UI
└── README.md         # This file
```

## Limitations

- Requires internet connection
- Windows: Use WSL (curses not natively available)
- Scrapes HTML which may break if RTT changes their site

## License

MIT License

## Acknowledgements

- [Real Time Trains](https://www.realtimetrains.co.uk/) for train data
- Network Rail for underlying data feeds

## How It Works

### Data Source

The application scrapes the detailed search pages from Real Time Trains. It parses the HTML to extract:

- Train headcode (e.g., 1L21)
- Origin and destination
- Planned and actual times
- Platform numbers
- Delay status
- Train operating company

### Train Classification

**Charter/Heritage trains** are identified by:
- Headcode with 'Z' as second character for passenger classes (0Z, 1Z, 2Z)
- Known charter operators (West Coast Railways, Locomotive Services, Vintage Trains, etc.)

**Freight trains** are identified by:
- Class marked as `nonpax` (non-passenger)
- Headcode starting with 4, 5, 6, 7, or 8
- Freight operator codes (DB, Freightliner, GBRf, etc.)

### Time Filtering

- **Passenger trains**: Only shows ±1 hour from current time
- **Freight trains**: Only shows ±1 hour from current time
- **Charter/Heritage**: Shows the entire day (so you don't miss that steam train!)

### Time Display

Times are shown in 24-hour format. Fractions are displayed for working timetable precision:
- ½ = 30 seconds
- ¼ = 15 seconds
- ¾ = 45 seconds

## Common Station Codes

| Code | Station |
|------|---------|
| LGM | Langley Mill |
| NOT | Nottingham |
| SHF | Sheffield |
| MAN | Manchester Piccadilly |
| LDS | Leeds |
| CHD | Chesterfield |
| ALF | Alfreton |
| ILN | Ilkeston |
| LIV | Liverpool Lime Street |
| BHM | Birmingham New Street |
| EUS | London Euston |
| STP | London St Pancras |
| KGX | London Kings Cross |

Find more station codes at [National Rail](https://www.nationalrail.co.uk/stations/).

## File Structure

```
rtt_terminal/
├── rtt_display.py    # Main entry point
├── config.py         # Configuration and constants
├── models.py         # Data classes (TrainService, StationData)
├── scraper.py        # HTML parsing and data fetching
├── display.py        # Curses UI implementation
└── README.md         # This file
```

## Limitations

- Requires internet connection
- Terminal must support colours (most modern terminals do)
- Windows support limited (curses not natively available - consider WSL)
- Scrapes HTML which may break if RTT changes their site structure

## Legal

This application is for personal, non-commercial use only. Train data is sourced from Real Time Trains, which in turn uses data from Network Rail, ATOC, and other sources. Please respect their terms of use and avoid excessive requests.

## Contributing

Suggestions for improvements:
- Sound alerts for approaching trains
- Filter by destination
- Save favourite stations
- Export data to file
- Historical analysis

## License

MIT License - see source files for details.

## Acknowledgements

- [Real Time Trains](https://www.realtimetrains.co.uk/) for providing excellent train data
- Network Rail for the underlying data feeds
- The UK rail enthusiast community
