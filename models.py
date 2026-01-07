"""
RTT Terminal Display - Data Models
"""
from dataclasses import dataclass, field
from datetime import datetime, time
from typing import Optional
from enum import Enum, auto


class TrainStatus(Enum):
    """Train running status"""
    ON_TIME = auto()
    EARLY = auto()
    SLIGHT_DELAY = auto()  # 1-5 mins
    HEAVY_DELAY = auto()   # 6+ mins
    CANCELLED = auto()
    NO_REPORT = auto()
    RUNS_AS_REQUIRED = auto()
    DEPARTED = auto()


class TrainCategory(Enum):
    """Train category for display sections"""
    STOPPING_PASSENGER = auto()
    PASSING_PASSENGER = auto()
    FREIGHT = auto()
    CHARTER_HERITAGE = auto()


@dataclass
class TrainService:
    """Represents a single train service"""
    # Core identification
    headcode: str                    # e.g., "1L21"
    uid: str                         # Service UID from URL
    service_url: str                 # Full URL to detailed page
    
    # Schedule info
    schedule_type: str               # WTT, VAR, STP
    
    # Locations
    origin: str                      # Origin station
    destination: str                 # Destination station
    
    # Times (as strings, may include fractions)
    planned_arrival: Optional[str] = None
    actual_arrival: Optional[str] = None
    planned_departure: Optional[str] = None
    actual_departure: Optional[str] = None
    
    # Platform
    platform: Optional[str] = None
    platform_confirmed: bool = False  # True if 'act', False if 'exp'
    
    # Operator
    toc: str = ""                    # Train Operating Company code
    
    # Train details
    coaches: Optional[int] = None
    
    # Status
    is_stopping: bool = True         # False if passing
    is_passenger: bool = True        # False if freight/ECS
    is_cancelled: bool = False
    is_past: bool = False            # If train has already departed
    runs_as_required: bool = False
    
    # Delay in minutes (positive = late, negative = early)
    delay_minutes: Optional[int] = None
    
    # Calculated category
    category: TrainCategory = TrainCategory.STOPPING_PASSENGER
    
    def get_status(self) -> TrainStatus:
        """Determine the train's current status"""
        if self.is_cancelled:
            return TrainStatus.CANCELLED
        if self.runs_as_required:
            return TrainStatus.RUNS_AS_REQUIRED
        if self.is_past:
            return TrainStatus.DEPARTED
        if self.delay_minutes is None:
            return TrainStatus.NO_REPORT
        if self.delay_minutes <= -1:
            return TrainStatus.EARLY
        if self.delay_minutes <= 0:
            return TrainStatus.ON_TIME
        if self.delay_minutes <= 5:
            return TrainStatus.SLIGHT_DELAY
        return TrainStatus.HEAVY_DELAY
    
    def get_display_time(self) -> str:
        """Get the primary display time (departure preferred)"""
        return self.planned_departure or self.planned_arrival or "----"
    
    def get_delay_display(self) -> str:
        """Get formatted delay string"""
        if self.is_cancelled:
            return "CANX"
        if self.runs_as_required:
            return "(Q)"
        if self.delay_minutes is None:
            return ""
        if self.delay_minutes == 0:
            return "RT"  # Right Time
        if self.delay_minutes > 0:
            return f"+{self.delay_minutes}"
        return str(self.delay_minutes)  # Already has minus sign
    
    def get_sort_time(self) -> str:
        """Get time value for sorting (departure preferred)"""
        time_str = self.planned_departure or self.planned_arrival or "9999"
        # Remove fractions for sorting
        return time_str.replace("½", ".5").replace("¼", ".25").replace("¾", ".75")
    
    def __lt__(self, other: 'TrainService') -> bool:
        """Sort by departure time"""
        return self.get_sort_time() < other.get_sort_time()


@dataclass  
class StationData:
    """Container for all train data at a station"""
    station_code: str
    station_name: str
    date: str
    last_updated: datetime
    
    # Categorized trains
    stopping_passenger: list[TrainService] = field(default_factory=list)
    passing_passenger: list[TrainService] = field(default_factory=list)
    freight: list[TrainService] = field(default_factory=list)
    charter_heritage: list[TrainService] = field(default_factory=list)
    
    def total_services(self) -> int:
        """Total number of services"""
        return (len(self.stopping_passenger) + len(self.passing_passenger) + 
                len(self.freight) + len(self.charter_heritage))
    
    def sort_all(self):
        """Sort all train lists by time"""
        self.stopping_passenger.sort()
        self.passing_passenger.sort()
        self.freight.sort()
        self.charter_heritage.sort()
