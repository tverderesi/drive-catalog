"""Thread-safe background job with a coalesced progress observer."""
from threading import Lock, Thread
from queue import Empty, Queue


class BackgroundJob:
    """Worker code receives a report callback; consumers poll from their UI thread."""

    def __init__(self, work):
        self._lock = Lock()
        self._latest = None
        self._result = Queue(maxsize=1)
        self._thread = Thread(target=self._run, args=(work,), daemon=True)
        self._thread.start()

    def _report(self, *data):
        with self._lock:
            self._latest = data

    def _run(self, work):
        try:
            result = work(self._report)
        except Exception as error:
            self._result.put(('error', error))
        else:
            self._result.put(('complete', result))

    def poll(self):
        with self._lock:
            latest, self._latest = self._latest, None
        try:
            result = self._result.get_nowait()
        except Empty:
            result = None
        return latest, result
