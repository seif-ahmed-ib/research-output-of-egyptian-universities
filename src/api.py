"""One HTTP client for every online source: timeouts, retries, delay, request cap (Member 2)."""
import re
import time

import requests

from .logging_utils import get_logger

RETRY_STATUSES = {429, 500, 502, 503, 504}
SECRET_PARAMETERS = re.compile(r"(api_key|mailto)=[^&]*")


class CollectionError(RuntimeError):
    """A request failed for good or the request cap was reached."""


def public_url(url: str) -> str:
    """Remove the API key and e-mail before a URL is logged or stored."""
    cleaned = SECRET_PARAMETERS.sub("", url)
    return re.sub(r"&{2,}", "&", cleaned).replace("?&", "?").rstrip("?&")


class HttpClient:
    def __init__(self, settings, contact_email, session=None, sleep=time.sleep):
        self.settings = settings
        self.session = session or requests.Session()
        self.sleep = sleep
        self.requests_made = 0
        self.session.headers.update({
            "User-Agent": f"Project23-DataWrangling-Student/1.0 (mailto:{contact_email})",
        })
        self._last_request = 0.0

    def get(self, url, params=None):
        last_error = ""
        for attempt in range(1, self.settings["max_retries"] + 1):
            if self.requests_made >= self.settings["max_requests"]:
                raise CollectionError("request cap http.max_requests reached")
            wait = self.settings["min_delay_seconds"] - (time.monotonic() - self._last_request)
            if wait > 0:
                self.sleep(wait)
            self.requests_made += 1
            self._last_request = time.monotonic()
            retry_after = None
            try:
                response = self.session.get(url, params=params, timeout=self.settings["timeout_seconds"])
                if response.status_code == 200:
                    return response
                last_error = f"HTTP {response.status_code}"
                if response.status_code not in RETRY_STATUSES:
                    break
                retry_after = response.headers.get("Retry-After")
            except requests.RequestException as error:
                last_error = type(error).__name__
            if attempt < self.settings["max_retries"]:
                pause = self.settings["backoff_seconds"] * 2 ** (attempt - 1)
                if retry_after and retry_after.isdigit():
                    if int(retry_after) > 300:  # daily budget exhausted: stop, do not hammer
                        break
                    pause = max(pause, int(retry_after))
                get_logger().warning("retry %d after %s: %s", attempt, last_error, public_url(url))
                self.sleep(pause)
        raise CollectionError(f"{last_error} for {public_url(url)}")

    def get_json(self, url, params=None):
        response = self.get(url, params)
        try:
            return response.json()
        except ValueError as error:
            raise CollectionError(f"invalid JSON from {public_url(url)}") from error
