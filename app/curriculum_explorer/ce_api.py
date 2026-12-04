# Curriculum Explorer - non-blocking Oak Open API client for Badgeware.
# Wraps fetch.AsyncFetch (frozen into the Tufty firmware) so the UI keeps
# drawing while a request is in flight. Call poll() once per frame.

import gc

import wifi
from fetch import AsyncFetch

from ce_logic import API_HOST, http_message

IDLE = 0
CONNECTING = 1
LOADING = 2
DONE = 3
ERROR = 4

# Largest response we accept. A KS4 science year (every exam subject and tier)
# is about 60 KB; unit and lesson summaries are a few KB.
MAX_RESPONSE_BYTES = 512 * 1024


class OakClient:
    def __init__(self, api_key):
        self._headers = {
            "Authorization": "Bearer " + api_key,
            "Accept": "application/json",
        }
        self._fetch = None
        self._path = None
        self.state = IDLE
        self.data = None
        self.error = None
        self.status = None      # HTTP status of the last finished request

    def _new_fetch(self):
        f = AsyncFetch(API_HOST, use_tls=True, max_bytes=MAX_RESPONSE_BYTES, timeout=20)
        f.on_error(lambda _f: True)  # handle HTTP errors ourselves, don't raise
        return f

    def get(self, path):
        """Start a GET request. Results arrive via poll()."""
        self._path = path
        self.data = None
        self.error = None
        self.status = None
        self.state = CONNECTING
        gc.collect()

    def cancel(self):
        if self._fetch is not None:
            self._fetch.reset()
        self._path = None
        self.state = IDLE

    def poll(self):
        """Advance the request; returns the state (DONE -> .data, ERROR -> .error)."""
        if self.state == CONNECTING:
            if not wifi.connect():
                return self.state
            if self._fetch is None:
                self._fetch = self._new_fetch()
            try:
                self._fetch.fetch(self._path, headers=self._headers)
            except Exception as e:  # e.g. a previous fetch left running
                self._fetch.reset()
                self._fetch = None
                self._fail("Couldn't start the request: %s" % e)
                return self.state
            self.state = LOADING

        if self.state == LOADING:
            try:
                status = self._fetch.update()
            except Exception as e:
                # Network/TLS failure: drop the connection so the next request reconnects
                self._fetch.reset()
                self._fetch = None
                self._fail("Network error: %s" % e)
                return self.state

            if status == AsyncFetch.DONE:
                self.status = self._fetch.http_status or 200
                try:
                    self.data = self._fetch.to_json()
                    self.state = DONE
                except Exception as e:
                    self._fail("The response couldn't be read: %s" % e)
                self._fetch.reset()  # free the response buffer
                gc.collect()
            elif status == AsyncFetch.ERROR:
                self.status = self._fetch.http_status
                self._fetch.reset()
                self._fail(http_message(self.status))
        return self.state

    def _fail(self, message):
        self.error = message
        self.state = ERROR

    @property
    def wifi_status(self):
        return wifi.status()[1]
