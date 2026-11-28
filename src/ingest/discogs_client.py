import os
from dotenv import load_dotenv
import requests
import time
import logging

#CONSTANTS
RATE_LIMIT_THRESHOLD = 10
SHORT_SLEEP = 0.25
LONG_SLEEP = 3
MAX_RETRIES = 5
BACKOFF_BASE = 2     # seconds

# Loads variables from .env into the environment
load_dotenv()

# Initiating logger
logger = logging.getLogger(__name__)

# Retrieving token
DISCOGS_TOKEN = os.getenv("DISCOGS_TOKEN")

if not DISCOGS_TOKEN:
    raise RuntimeError(
        "DISCOGS_TOKEN is not set. Add a line DISCOGS_TOKEN=your_token "
        "to the .env file in the project root. "
        "Get a token at https://www.discogs.com/settings/developers"
)

BASE = "https://api.discogs.com"

HEADERS = {
    "User-Agent": "vinyl_rhythm/0.1",
    "Authorization": f"Discogs token={DISCOGS_TOKEN}",
}

session = requests.Session()
session.headers.update(HEADERS)

def fetch_discogs(endpoint, params=None):
    if not endpoint.startswith(BASE):
        endpoint = BASE + endpoint

    for attempt in range(MAX_RETRIES):
        resp = session.get(endpoint, params=params, timeout=10)
        logger.info("%s remaining=%s %s", resp.status_code, resp.headers.get("X-Discogs-Ratelimit-Remaining"), endpoint)

        remaining = int(resp.headers.get("X-Discogs-Ratelimit-Remaining", 0))
        if remaining < RATE_LIMIT_THRESHOLD:
            time.sleep(LONG_SLEEP)
        else:
            time.sleep(SHORT_SLEEP)
                
        if resp.status_code == 200:
            return resp.json()

        if resp.status_code == 404:
            return None
        
        if resp.status_code == 429:
            wait = BACKOFF_BASE * 2 ** attempt
            logger.warning("429 rate-limited, waiting %ss (attempt %s/%s)",  wait, attempt+1, MAX_RETRIES)
            time.sleep(wait)
            continue
        
        resp.raise_for_status()
    
        #This captures rare non-200 success code
        raise RuntimeError(f"Unexpected status {resp.status_code} for {resp.url}")
    
    raise RuntimeError(f"Gave up on {endpoint} after {MAX_RETRIES} rate-limited attempts")

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    
    start_time = time.time()
    for attempt in range(70):
        fetch_discogs("/oauth/identity")
        fetch_discogs("/releases/999999999999")
        
    elapsed = time.time() - start_time
    print(f"Total loop time: {elapsed:.2f} seconds")