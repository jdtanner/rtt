"""
RTT Terminal Display - Curses UI

Provides the terminal-based user interface using curses.
"""
import curses
import time
from datetime import datetime, timedelta
from typing import Optional, List, Tuple

from models import TrainService, StationData, TrainStatus, TrainCategory
from config import (
    ColorScheme, init_colors, REFRESH_INTERVAL,
    DEFAULT_STATION_CODE, DEFAULT_STATION_NAME, STATION_CODES
)
from scraper import fetch_station_data, parse_time_to_minutes


# Time window for filtering (real-time mode only)
TIME_WINDOW_PAST_HOURS = 1    # Hours before current time
TIME_WINDOW_FUTURE_HOURS = 2  # Hours after current time

# Column widths for consistent alignment
COL_WIDTHS = {
    'indicator': 2,   # "► " or "  "
    'schd': 6,        # "1234½ "
    'expd': 5,        # "1234 " or "CANX "
    'plt': 3,         # "1  "
    'dest': 22,       # Destination
    'orig': 22,       # Origin
}


class RTTDisplay:
    """Main display class for the RTT Terminal"""
    
    def __init__(self, stdscr: curses.window):
        self.stdscr = stdscr
        self.station_code = DEFAULT_STATION_CODE
        self.station_name = DEFAULT_STATION_NAME
        self.data: Optional[StationData] = None
        self.tomorrow_charters: List[TrainService] = []
        self.last_refresh = 0
        self.last_draw_time = 0
        self.scroll_offset = 0
        self.error_message: Optional[str] = None
        self.current_page = 0  # 0 = passenger, 1 = freight
        self.input_mode = False
        self.input_buffer = ""
        self.needs_full_redraw = True
        self.target_date: Optional[str] = None  # None = today (real-time mode)
        self.is_realtime_mode = True
        
        # Setup curses
        curses.curs_set(0)
        self.stdscr.nodelay(True)
        self.stdscr.keypad(True)
        init_colors()
        
    def run(self):
        """Main display loop"""
        while True:
            now = time.time()
            if now - self.last_refresh >= REFRESH_INTERVAL or self.data is None:
                self.refresh_data()
                self.last_refresh = now
                self.needs_full_redraw = True
            
            current_second = int(now)
            if self.needs_full_redraw or current_second != self.last_draw_time:
                self.draw()
                self.last_draw_time = current_second
                self.needs_full_redraw = False
            
            try:
                key = self.stdscr.getch()
            except:
                key = -1
                
            if key != -1:
                self.needs_full_redraw = True
                if self.input_mode:
                    self.handle_input_mode(key)
                else:
                    if self.handle_key(key):
                        break
            
            time.sleep(0.05)
    
    def refresh_data(self):
        """Fetch fresh data from RTT"""
        try:
            self.data = fetch_station_data(self.station_code, self.target_date)
            self.station_name = self.data.station_name
            self.error_message = None
            
            # In real-time mode, also fetch tomorrow's charters
            if self.is_realtime_mode:
                try:
                    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
                    tomorrow_data = fetch_station_data(self.station_code, tomorrow)
                    self.tomorrow_charters = tomorrow_data.charter_heritage
                except:
                    self.tomorrow_charters = []
            else:
                self.tomorrow_charters = []
                
        except Exception as e:
            self.error_message = str(e)
    
    def handle_key(self, key: int) -> bool:
        """Handle keyboard input. Returns True if should exit."""
        if key in (ord('q'), ord('Q')):
            return True
        elif key in (ord('r'), ord('R')):
            self.refresh_data()
            self.last_refresh = time.time()
        elif key in (ord('s'), ord('S')):
            self.input_mode = True
            self.input_buffer = ""
        elif key in (ord('f'), ord('F')):
            self.current_page = 1 - self.current_page
            self.scroll_offset = 0
        elif key == curses.KEY_DOWN:
            self.scroll_offset += 1
        elif key == curses.KEY_UP:
            self.scroll_offset = max(0, self.scroll_offset - 1)
        elif key == curses.KEY_PPAGE:
            self.scroll_offset = max(0, self.scroll_offset - 10)
        elif key == curses.KEY_NPAGE:
            self.scroll_offset += 10
        elif key == curses.KEY_HOME:
            self.scroll_offset = 0
        return False
    
    def handle_input_mode(self, key: int):
        """Handle station input mode."""
        if key == 27:  # Escape
            self.input_mode = False
            self.input_buffer = ""
        elif key in (curses.KEY_ENTER, 10, 13):
            self.input_mode = False
            if self.input_buffer:
                code = self.input_buffer.upper()
                self.station_code = code
                self.station_name = STATION_CODES.get(code, code)
                self.data = None
                self.scroll_offset = 0
                self.refresh_data()
                self.last_refresh = time.time()
            self.input_buffer = ""
        elif key in (curses.KEY_BACKSPACE, 127, 8):
            self.input_buffer = self.input_buffer[:-1]
        elif 32 <= key < 127:
            self.input_buffer += chr(key)
    
    def is_train_passed(self, train: TrainService) -> bool:
        """Check if a train has already passed based on actual/expected time"""
        if not self.is_realtime_mode:
            return False
            
        now = datetime.now()
        current_mins = now.hour * 60 + now.minute
        
        # Use actual time if available, otherwise scheduled
        time_str = train.actual_departure or train.planned_departure
        if not time_str:
            time_str = train.actual_arrival or train.planned_arrival
        
        if not time_str or time_str in ("(Q)", "CANX"):
            # For (Q) trains, use scheduled time
            time_str = train.planned_departure or train.planned_arrival
        
        if not time_str:
            return False
            
        train_mins = parse_time_to_minutes(time_str)
        if train_mins is None:
            return False
        
        # Handle midnight crossing
        if current_mins < 180 and train_mins > 1200:
            return True  # Late night train from "yesterday"
        
        return train_mins < current_mins - 1
    
    def filter_by_time_window(self, trains: List[TrainService], 
                               include_all: bool = False) -> List[TrainService]:
        """Filter trains to show only those within the time window."""
        if not self.is_realtime_mode or include_all:
            return trains
            
        now = datetime.now()
        current_mins = now.hour * 60 + now.minute
        
        min_time = current_mins - (TIME_WINDOW_PAST_HOURS * 60)
        max_time = current_mins + (TIME_WINDOW_FUTURE_HOURS * 60)
        
        filtered = []
        for train in trains:
            time_str = train.get_display_time()
            train_mins = parse_time_to_minutes(time_str)
            
            if train_mins is None:
                continue
            
            if min_time < 0:
                if train_mins >= (min_time + 1440) or train_mins <= max_time:
                    filtered.append(train)
            elif max_time >= 1440:
                if train_mins >= min_time or train_mins <= (max_time - 1440):
                    filtered.append(train)
            else:
                if min_time <= train_mins <= max_time:
                    filtered.append(train)
        
        return filtered
    
    def find_next_train(self, trains: List[TrainService]) -> Optional[str]:
        """Find the UID of the next train that hasn't departed yet"""
        if not self.is_realtime_mode:
            return trains[0].uid if trains else None
            
        for train in trains:
            if not self.is_train_passed(train) and not train.is_cancelled:
                return train.uid
        return None
    
    def format_row(self, indicator: str, schd: str, expd: str, plt: str, 
                   dest: str, orig: str, status: str) -> str:
        """Format a single row with consistent column alignment"""
        w = COL_WIDTHS
        return (f"{indicator:<{w['indicator']}}"
                f"{schd:<{w['schd']}}"
                f"{expd:<{w['expd']}} "
                f"{plt:<{w['plt']}}"
                f"{dest:<{w['dest']}} "
                f"{orig:<{w['orig']}} "
                f"{status}")
    
    def draw(self):
        """Draw the entire screen"""
        self.stdscr.erase()
        height, width = self.stdscr.getmaxyx()
        
        self.draw_header(width)
        
        if self.error_message:
            self.draw_error(height, width)
        elif self.data:
            if self.current_page == 0:
                self.draw_passenger_page(height, width)
            else:
                self.draw_freight_page(height, width)
        else:
            try:
                self.stdscr.addstr(3, 2, "Loading...")
            except curses.error:
                pass
        
        self.draw_footer(height, width)
        
        if self.input_mode:
            self.draw_input_box(height, width)
        
        self.stdscr.noutrefresh()
        curses.doupdate()
    
    def draw_header(self, width: int):
        """Draw the header section"""
        self.stdscr.attron(curses.color_pair(ColorScheme.HEADER) | curses.A_BOLD)
        try:
            self.stdscr.addstr(0, 0, "═" * (width - 1))
            
            now = datetime.now()
            time_str = now.strftime("%H:%M:%S")
            page_name = "PASSENGER" if self.current_page == 0 else "FREIGHT"
            
            if self.is_realtime_mode:
                station_text = f"  {self.station_name} [{self.station_code}] - {page_name}"
            else:
                station_text = f"  {self.station_name} [{self.station_code}] - {page_name} - {self.target_date}"
            
            update_text = f"Updated: {time_str}  "
            
            self.stdscr.addstr(1, 0, station_text[:width-len(update_text)-2])
            self.stdscr.addstr(1, width - len(update_text) - 1, update_text)
            self.stdscr.addstr(2, 0, "═" * (width - 1))
        except curses.error:
            pass
        self.stdscr.attroff(curses.color_pair(ColorScheme.HEADER) | curses.A_BOLD)
    
    def draw_error(self, height: int, width: int):
        """Draw error message"""
        self.stdscr.attron(curses.color_pair(ColorScheme.HEAVY_DELAY) | curses.A_BOLD)
        try:
            self.stdscr.addstr(4, 2, f"Error: {self.error_message}"[:width-4])
        except curses.error:
            pass
        self.stdscr.attroff(curses.color_pair(ColorScheme.HEAVY_DELAY) | curses.A_BOLD)
    
    def draw_section_header(self, row: int, width: int, title: str, color: int) -> int:
        """Draw a section header. Returns number of rows used."""
        self.stdscr.attron(curses.color_pair(color) | curses.A_BOLD)
        try:
            self.stdscr.addstr(row, 1, "─" * (width - 3))
            self.stdscr.addstr(row + 1, 2, title[:width-4])
        except curses.error:
            pass
        self.stdscr.attroff(curses.color_pair(color) | curses.A_BOLD)
        return 2
    
    def draw_column_headers(self, row: int, width: int) -> int:
        """Draw column headers. Returns number of rows used."""
        header = self.format_row("", "Schd", "Expd", "Plt", "Destination", "Origin", "Status")
        self.stdscr.attron(curses.A_DIM)
        try:
            self.stdscr.addstr(row, 1, header[:width-2])
        except curses.error:
            pass
        self.stdscr.attroff(curses.A_DIM)
        return 1
    
    def draw_train_row(self, row: int, width: int, train: TrainService, is_next: bool) -> int:
        """Draw a single train row. Returns number of rows used."""
        is_passed = self.is_train_passed(train)
        status = train.get_status()
        color, attrs = self._get_train_colors(train, status, is_next, is_passed)
        
        # Build components
        indicator = "►" if is_next else ""
        schd = (train.planned_departure or train.planned_arrival or "----")[:5]
        
        if train.is_cancelled:
            expd = "CANX"
        elif train.runs_as_required:
            expd = "(Q)"
        elif train.actual_departure:
            expd = train.actual_departure[:5]
        elif train.actual_arrival and not train.planned_departure:
            expd = train.actual_arrival[:5]
        else:
            expd = "-"
        
        plt = (train.platform or "-")[:3]
        dest = train.destination[:COL_WIDTHS['dest']]
        orig = train.origin[:COL_WIDTHS['orig']]
        status_str = self._format_delay_status(train)
        
        line = self.format_row(indicator, schd, expd, plt, dest, orig, status_str)
        
        self.stdscr.attron(color | attrs)
        try:
            self.stdscr.addstr(row, 1, line[:width-2])
        except curses.error:
            pass
        self.stdscr.attroff(color | attrs)
        return 1
    
    def _format_delay_status(self, train: TrainService) -> str:
        """Format delay as human-readable status with headcode"""
        hc = train.headcode
        
        if train.is_cancelled:
            return f"Cancelled ({hc})"
        if train.runs_as_required:
            return f"(Q) ({hc})"
        
        prefix = "Pass " if not train.is_stopping else ""
        
        if train.delay_minutes is None:
            if not train.is_stopping:
                return f"Pass ({hc})"
            return f"No report ({hc})"
        
        if train.delay_minutes == 0:
            return f"{prefix}On time ({hc})"
        elif train.delay_minutes < 0:
            m = abs(train.delay_minutes)
            return f"{prefix}{m} min{'s' if m != 1 else ''} early ({hc})"
        else:
            m = train.delay_minutes
            return f"{prefix}{m} min{'s' if m != 1 else ''} late ({hc})"
    
    def _get_train_colors(self, train: TrainService, status: TrainStatus, 
                          is_next: bool, is_passed: bool) -> Tuple[int, int]:
        """Get color pair and attributes for a train"""
        if is_passed:
            return curses.color_pair(ColorScheme.PAST), curses.A_DIM
        
        attrs = curses.A_BOLD if is_next else 0
        
        if train.category == TrainCategory.CHARTER_HERITAGE:
            return curses.color_pair(ColorScheme.CHARTER), attrs
        
        if status == TrainStatus.CANCELLED:
            return curses.color_pair(ColorScheme.CANCELLED), curses.A_BOLD
        elif status == TrainStatus.HEAVY_DELAY:
            return curses.color_pair(ColorScheme.HEAVY_DELAY), attrs
        elif status == TrainStatus.SLIGHT_DELAY:
            return curses.color_pair(ColorScheme.SLIGHT_DELAY), attrs
        elif status in (TrainStatus.ON_TIME, TrainStatus.EARLY):
            return curses.color_pair(ColorScheme.ON_TIME), attrs
        
        return curses.color_pair(ColorScheme.NORMAL), attrs
    
    def draw_passenger_page(self, height: int, width: int):
        """Draw the passenger services page"""
        if not self.data:
            return
        
        max_row = height - 3
        
        # Filter trains
        stopping = self.filter_by_time_window(self.data.stopping_passenger)
        passing = self.filter_by_time_window(self.data.passing_passenger)
        charter_today = self.data.charter_heritage
        charter_tomorrow = self.tomorrow_charters if self.is_realtime_mode else []
        
        # Find next trains
        next_stopping = self.find_next_train(stopping)
        next_passing = self.find_next_train(passing)
        next_charter = self.find_next_train(charter_today)
        
        # Build flat list of items to render
        items = []
        
        if stopping:
            items.append(('section', "STOPPING PASSENGER", ColorScheme.ON_TIME))
            items.append(('headers', None, None))
            for t in stopping:
                items.append(('train', t, next_stopping))
            items.append(('spacer', None, None))
        
        if passing:
            items.append(('section', "NON-STOPPING PASSENGER", ColorScheme.NEXT_TRAIN))
            items.append(('headers', None, None))
            for t in passing:
                items.append(('train', t, next_passing))
            items.append(('spacer', None, None))
        
        if charter_today or charter_tomorrow:
            title = "CHARTER / HERITAGE (today)" if charter_tomorrow else "CHARTER / HERITAGE"
            items.append(('section', title, ColorScheme.CHARTER))
            items.append(('headers', None, None))
            for t in charter_today:
                items.append(('train', t, next_charter))
            
            if charter_tomorrow:
                items.append(('spacer', None, None))
                items.append(('section', "CHARTER / HERITAGE (tomorrow)", ColorScheme.CHARTER))
                items.append(('headers', None, None))
                for t in charter_tomorrow:
                    items.append(('train', t, None))
        
        if not items:
            try:
                self.stdscr.addstr(4, 2, "No trains in the current time window")
            except curses.error:
                pass
            return
        
        self._render_items(items, 3, max_row, width)
    
    def draw_freight_page(self, height: int, width: int):
        """Draw the freight services page"""
        if not self.data:
            return
        
        max_row = height - 3
        freight = self.filter_by_time_window(self.data.freight)
        next_freight = self.find_next_train(freight)
        
        items = []
        if freight:
            items.append(('section', "FREIGHT SERVICES", ColorScheme.FREIGHT))
            items.append(('headers', None, None))
            for t in freight:
                items.append(('train', t, next_freight))
        
        if not items:
            try:
                self.stdscr.addstr(4, 2, "No freight in the current time window")
            except curses.error:
                pass
            return
        
        self._render_items(items, 3, max_row, width)
    
    def _render_items(self, items: list, start_row: int, max_row: int, width: int):
        """Render display items with scrolling support"""
        # Apply scroll offset
        visible = items[self.scroll_offset:]
        row = start_row
        
        for item_type, content, extra in visible:
            if row >= max_row:
                break
            
            if item_type == 'section':
                rows_used = self.draw_section_header(row, width, content, extra)
                row += rows_used
            elif item_type == 'headers':
                rows_used = self.draw_column_headers(row, width)
                row += rows_used
            elif item_type == 'train':
                is_next = (extra == content.uid) if extra else False
                rows_used = self.draw_train_row(row, width, content, is_next)
                row += rows_used
            elif item_type == 'spacer':
                row += 1
    
    def draw_footer(self, height: int, width: int):
        """Draw the footer"""
        footer_row = height - 2
        
        self.stdscr.attron(curses.color_pair(ColorScheme.HEADER))
        try:
            self.stdscr.addstr(footer_row, 0, "─" * (width - 1))
        except curses.error:
            pass
        self.stdscr.attroff(curses.color_pair(ColorScheme.HEADER))
        
        page_hint = "[F] Freight" if self.current_page == 0 else "[F] Passenger"
        keys = f"  [Q]uit  [R]efresh  [S]tation  {page_hint}  [↑↓] Scroll"
        
        now = time.time()
        next_refresh = max(0, int(REFRESH_INTERVAL - (now - self.last_refresh)))
        refresh_text = f"Refresh: {next_refresh}s  "
        
        self.stdscr.attron(curses.A_DIM)
        try:
            self.stdscr.addstr(height - 1, 0, keys[:width-len(refresh_text)-1])
            self.stdscr.addstr(height - 1, width - len(refresh_text) - 1, refresh_text)
        except curses.error:
            pass
        self.stdscr.attroff(curses.A_DIM)
    
    def draw_input_box(self, height: int, width: int):
        """Draw station input dialog"""
        box_width = 40
        box_height = 5
        start_y = (height - box_height) // 2
        start_x = (width - box_width) // 2
        
        try:
            self.stdscr.attron(curses.color_pair(ColorScheme.HEADER) | curses.A_BOLD)
            for y in range(box_height):
                self.stdscr.addstr(start_y + y, start_x, " " * box_width)
            
            self.stdscr.addstr(start_y, start_x, "╔" + "═" * (box_width - 2) + "╗")
            for y in range(1, box_height - 1):
                self.stdscr.addstr(start_y + y, start_x, "║")
                self.stdscr.addstr(start_y + y, start_x + box_width - 1, "║")
            self.stdscr.addstr(start_y + box_height - 1, start_x, "╚" + "═" * (box_width - 2) + "╝")
            
            self.stdscr.addstr(start_y + 1, start_x + 2, "Enter Station Code (e.g. NOT):")
            self.stdscr.attroff(curses.color_pair(ColorScheme.HEADER) | curses.A_BOLD)
            
            field_y = start_y + 2
            field_x = start_x + 2
            self.stdscr.addstr(field_y, field_x, self.input_buffer.upper().ljust(box_width - 4))
            curses.curs_set(1)
            self.stdscr.move(field_y, field_x + len(self.input_buffer))
        except curses.error:
            pass


def main(stdscr):
    """Entry point for curses wrapper"""
    display = RTTDisplay(stdscr)
    display.run()


def run():
    """Public entry point"""
    curses.wrapper(main)
