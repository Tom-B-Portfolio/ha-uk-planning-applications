"""Constants for UK Planning Applications."""

DOMAIN = "uk_planning_applications"

API_URL = "https://www.planit.org.uk/api/applics/json"
# PlanIt asks for an identifier that includes the caller's email address.
USER_AGENT = (
    "ha-uk-planning-applications/0.1.0 "
    "(+https://github.com/Tom-B-Portfolio/ha-uk-planning-applications; {email})"
)

# PlanIt's guidelines: at least 60 seconds between requests, run overnight.
MIN_REQUEST_GAP = 65
RETRY_AFTER_FAILURE = 3600
NIGHT_START_HOUR = 18
NIGHT_MINUTES = 12 * 60 - 5

LOOKBACK_DAYS = 120
PAGE_SIZE = 500
MIN_RADIUS = 50
MAX_RADIUS = 5000
DEFAULT_RADIUS = 500

FIELDS = (
    "name",
    "uid",
    "address",
    "description",
    "app_state",
    "app_type",
    "app_size",
    "start_date",
    "decided_date",
    "consulted_date",
    "location_x",
    "location_y",
    "url",
    "link",
)

ATTRIBUTION = (
    "Data from UK PlanIt (planit.org.uk). Contains OS data © Crown copyright and "
    "database right, Royal Mail data © Royal Mail copyright and database right, and "
    "National Statistics data © Crown copyright and database right."
)
