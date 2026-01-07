"""
RTT Terminal Display - Web Scraper

Parses Real Time Trains HTML to extract train service information.
"""
import re
import html
from datetime import datetime, timedelta
from typing import Optional
from urllib.request import urlopen, Request
from urllib.error import URLError, HTTPError
from html.parser import HTMLParser

from models import TrainService, StationData, TrainCategory
from config import (
    RTT_BASE_URL, CHARTER_OPERATORS, FREIGHT_OPERATORS,
    PAST_HOURS_TO_SHOW
)


class RTTServiceParser(HTMLParser):
    """
    Custom HTML parser for RTT service listings.
    
    Parses the <a class="service..."> elements from station pages.
    """
    
    def __init__(self):
        super().__init__()
        self.services: list[dict] = []
        self.current_service: Optional[dict] = None
        self.current_div_class: str = ""
        self.capture_text: bool = False
        self.current_text: str = ""
        self.in_span: bool = False
        
    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]):
        attrs_dict = dict(attrs)
        
        if tag == "a":
            class_attr = attrs_dict.get("class", "")
            if "service" in class_attr:
                # Start a new service
                self.current_service = {
                    "classes": class_attr,
                    "href": attrs_dict.get("href", ""),
                }
                
        elif tag == "div" and self.current_service is not None:
            self.current_div_class = attrs_dict.get("class", "")
            self.capture_text = True
            self.current_text = ""
            
        elif tag == "span" and self.current_service is not None:
            self.in_span = True
            
    def handle_endtag(self, tag: str):
        if tag == "a" and self.current_service is not None:
            self.services.append(self.current_service)
            self.current_service = None
            
        elif tag == "div" and self.capture_text:
            self._store_div_data()
            self.capture_text = False
            self.current_div_class = ""
            self.current_text = ""
            
        elif tag == "span":
            self.in_span = False
            
    def handle_data(self, data: str):
        if self.capture_text:
            self.current_text += data
            
    def handle_entityref(self, name: str):
        """Handle HTML entities like &frac12;"""
        if self.capture_text:
            entity_map = {
                "frac12": "½",
                "frac14": "¼", 
                "frac34": "¾",
            }
            self.current_text += entity_map.get(name, f"&{name};")
            
    def _store_div_data(self):
        """Store the captured div data in the current service"""
        if self.current_service is None:
            return
            
        text = self.current_text.strip()
        div_class = self.current_div_class
        
        if "stp" in div_class:
            self.current_service["stp"] = text
        elif "tid" in div_class:
            self.current_service["tid"] = text
        elif "toc" in div_class:
            self.current_service["toc"] = text
        elif "platform" in div_class:
            self.current_service["platform"] = text
            self.current_service["platform_confirmed"] = "act" in div_class
        elif "cars" in div_class and text:
            try:
                self.current_service["coaches"] = int(text)
            except ValueError:
                pass
        elif "location" in div_class:
            if " o " in div_class or div_class.endswith(" o"):
                self.current_service["origin"] = text
            elif " d " in div_class or div_class.endswith(" d"):
                self.current_service["destination"] = text
        elif "time" in div_class:
            is_plan = "plan" in div_class
            is_real = "real" in div_class
            is_arr = " a " in div_class or div_class.endswith(" a")
            is_dep = " d " in div_class
            
            if is_plan and is_arr:
                self.current_service["plan_arr"] = text
                self.current_service["is_pass_arr"] = "pass" in div_class
            elif is_plan and is_dep:
                self.current_service["plan_dep"] = text
                self.current_service["is_pass_dep"] = "pass" in div_class
            elif is_real and is_arr:
                self.current_service["real_arr"] = text
            elif is_real and is_dep:
                self.current_service["real_dep"] = text
                self.current_service["real_dep_class"] = div_class


def parse_time_to_minutes(time_str: str) -> Optional[int]:
    """
    Convert time string like '1423½' to minutes since midnight.
    Returns None if parsing fails.
    """
    if not time_str or time_str in ("pass", "----", "N/R", "Cancel"):
        return None
        
    # Handle fractions
    fraction = 0
    if "½" in time_str:
        fraction = 0.5
        time_str = time_str.replace("½", "")
    elif "¼" in time_str:
        fraction = 0.25
        time_str = time_str.replace("¼", "")
    elif "¾" in time_str:
        fraction = 0.75
        time_str = time_str.replace("¾", "")
    
    # Remove any remaining non-digits
    time_str = re.sub(r'[^\d]', '', time_str)
    
    if len(time_str) != 4:
        return None
        
    try:
        hours = int(time_str[:2])
        mins = int(time_str[2:])
        return hours * 60 + mins + fraction
    except ValueError:
        return None


def calculate_delay(planned: str, actual: str) -> Optional[int]:
    """Calculate delay in minutes between planned and actual times"""
    plan_mins = parse_time_to_minutes(planned)
    actual_mins = parse_time_to_minutes(actual)
    
    if plan_mins is None or actual_mins is None:
        return None
    
    # Handle midnight crossing
    delay = actual_mins - plan_mins
    if delay > 720:  # More than 12 hours - probably crossed midnight
        delay -= 1440
    elif delay < -720:
        delay += 1440
        
    return round(delay)


def is_charter_train(headcode: str, toc: str, is_passenger: bool) -> bool:
    """
    Determine if a train is a charter/heritage service.
    
    Charter trains are identified by:
    - Known charter operator TOC code (LS, WC, VT, etc.)
    - AND optionally a Z headcode pattern
    
    Note: 0Z, 1Z, 2Z headcodes alone do NOT make a train a charter.
    Many 0Z moves are just light engine movements for freight companies.
    The TOC code must be a known charter operator.
    """
    # Only mark as charter if the TOC is a known charter operator
    if toc.upper() in CHARTER_OPERATORS:
        return True
    
    # For passenger trains with Z headcode, check if destination/origin
    # suggests it's a railtour (this is a fallback, TOC is primary)
    # But we need the TOC to be passenger-related, not ZZ (freight)
    if len(headcode) >= 2 and headcode[1].upper() == 'Z':
        if headcode[0] in '12' and toc.upper() not in ('ZZ', 'ZZ'):
            # 1Z or 2Z with a passenger TOC could be a charter
            return True
    
    return False


def is_freight_train(headcode: str, toc: str, is_passenger: bool) -> bool:
    """Determine if a train is a freight service"""
    if not is_passenger:
        return True
    
    # Freight headcodes start with 4, 5, 6, 7, or 8
    if headcode and headcode[0] in "45678":
        return True
        
    if toc.upper() in FREIGHT_OPERATORS:
        return True
        
    return False


def is_train_past(time_str: str, reference_time: datetime) -> bool:
    """Check if a train's time is in the past (beyond the lookback window)"""
    train_mins = parse_time_to_minutes(time_str)
    if train_mins is None:
        return False
    
    # Calculate cutoff (current time minus lookback)
    cutoff = reference_time - timedelta(hours=PAST_HOURS_TO_SHOW)
    cutoff_mins = cutoff.hour * 60 + cutoff.minute
    current_mins = reference_time.hour * 60 + reference_time.minute
    
    # Handle midnight crossing
    if cutoff_mins < 0:
        cutoff_mins += 1440
    
    # Train is past if it's before the cutoff and we're not close to midnight
    if current_mins > 180:  # After 3am - normal logic
        return train_mins < cutoff_mins
    else:
        # Near midnight - more complex logic needed
        if train_mins > 1200:  # Train time is in late evening
            return False  # These are future trains for tomorrow
        return train_mins < cutoff_mins


def parse_service_data(raw: dict, reference_time: datetime) -> TrainService:
    """Convert raw parsed data to a TrainService object"""
    
    # Extract URL and UID
    href = raw.get("href", "")
    uid_match = re.search(r'/service/gb-nr:([^/]+)/', href)
    uid = uid_match.group(1) if uid_match else ""
    
    # Determine if stopping or passing
    is_pass_arr = raw.get("is_pass_arr", False)
    is_pass_dep = raw.get("is_pass_dep", False)
    is_stopping = not (is_pass_arr or is_pass_dep)
    
    # Determine if passenger
    classes = raw.get("classes", "")
    is_passenger = "nonpax" not in classes
    
    # Get times
    plan_arr = raw.get("plan_arr", "").replace("pass", "")
    plan_dep = raw.get("plan_dep", "").replace("pass", "")
    real_arr = raw.get("real_arr", "")
    real_dep = raw.get("real_dep", "")
    
    # Clean up real times
    if real_arr in ("", "N/R"):
        real_arr = None
    if real_dep in ("", "N/R"):
        real_dep = None
    
    # Check for cancellation
    real_dep_class = raw.get("real_dep_class", "")
    is_cancelled = "canx" in real_dep_class
    runs_as_required = "rrq" in real_dep_class
    
    # Calculate delay
    delay = None
    if not is_cancelled and not runs_as_required:
        if real_dep and plan_dep:
            delay = calculate_delay(plan_dep, real_dep)
        elif real_arr and plan_arr:
            delay = calculate_delay(plan_arr, real_arr)
    
    # Get headcode and TOC
    headcode = raw.get("tid", "")
    toc = raw.get("toc", "")
    
    # Determine category
    if is_charter_train(headcode, toc, is_passenger):
        category = TrainCategory.CHARTER_HERITAGE
    elif is_freight_train(headcode, toc, is_passenger):
        category = TrainCategory.FREIGHT
    elif is_stopping:
        category = TrainCategory.STOPPING_PASSENGER
    else:
        category = TrainCategory.PASSING_PASSENGER
    
    # Check if train is in the past
    display_time = plan_dep if plan_dep else plan_arr
    is_past = is_train_past(display_time, reference_time)
    
    # If it has actual times and delay is negative or zero, might have departed
    if real_dep and delay is not None and delay <= 0:
        # Check if the actual departure time has passed
        actual_mins = parse_time_to_minutes(real_dep)
        current_mins = reference_time.hour * 60 + reference_time.minute
        if actual_mins and actual_mins < current_mins - 5:
            is_past = True
    
    return TrainService(
        headcode=headcode,
        uid=uid,
        service_url=RTT_BASE_URL + href,
        schedule_type=raw.get("stp", ""),
        origin=raw.get("origin", "Unknown"),
        destination=raw.get("destination", "Unknown"),
        planned_arrival=plan_arr if plan_arr else None,
        actual_arrival=real_arr,
        planned_departure=plan_dep if plan_dep else None,
        actual_departure=real_dep if isinstance(real_dep, str) else None,
        platform=raw.get("platform", ""),
        platform_confirmed=raw.get("platform_confirmed", False),
        toc=toc,
        coaches=raw.get("coaches"),
        is_stopping=is_stopping,
        is_passenger=is_passenger,
        is_cancelled=is_cancelled,
        is_past=is_past,
        runs_as_required=runs_as_required,
        delay_minutes=delay,
        category=category,
    )


def fetch_station_data(station_code: str, date: Optional[str] = None) -> StationData:
    """
    Fetch and parse train data for a station.
    
    Args:
        station_code: Three-letter station code (e.g., 'LGM')
        date: Optional date string in YYYY-MM-DD format
        
    Returns:
        StationData object with categorized trains
    """
    now = datetime.now()
    
    if date is None:
        date = now.strftime("%Y-%m-%d")
    
    # Build URL
    url = f"{RTT_BASE_URL}/search/detailed/gb-nr:{station_code}/{date}/0000-2359"
    
    # Fetch HTML
    try:
        req = Request(url, headers={
            'User-Agent': 'RTT-Terminal-Display/1.0 (Personal Use)'
        })
        with urlopen(req, timeout=30) as response:
            html_content = response.read().decode('utf-8')
    except (URLError, HTTPError) as e:
        raise ConnectionError(f"Failed to fetch data: {e}")
    
    # Extract station name from title
    station_name = station_code
    title_match = re.search(r'from\s+([^<]+?)\s+all\s+day', html_content, re.IGNORECASE)
    if title_match:
        station_name = title_match.group(1).strip()
    
    # Parse services
    parser = RTTServiceParser()
    parser.feed(html_content)
    
    # Convert to TrainService objects
    services = [parse_service_data(raw, now) for raw in parser.services]
    
    # Categorize
    stopping_passenger = []
    passing_passenger = []
    freight = []
    charter_heritage = []
    
    for svc in services:
        if svc.category == TrainCategory.CHARTER_HERITAGE:
            charter_heritage.append(svc)
        elif svc.category == TrainCategory.FREIGHT:
            freight.append(svc)
        elif svc.category == TrainCategory.PASSING_PASSENGER:
            passing_passenger.append(svc)
        else:
            stopping_passenger.append(svc)
    
    # Create station data
    data = StationData(
        station_code=station_code,
        station_name=station_name,
        date=date,
        last_updated=now,
        stopping_passenger=stopping_passenger,
        passing_passenger=passing_passenger,
        freight=freight,
        charter_heritage=charter_heritage,
    )
    
    data.sort_all()
    return data


def fetch_service_details(service_url: str) -> dict:
    """
    Fetch additional details for a specific service.
    
    Returns dict with operator name, facilities, etc.
    Currently a placeholder for future enhancement.
    """
    # For now, return empty - could be expanded to fetch full service page
    return {}
