"""Optional Aqua/Tk bridge for app-local macOS trackpad magnification."""

import logging
from math import isfinite
from tkinter import TclError


_LOG = logging.getLogger(__name__)


def _load_appkit():
    # Keep the ordinary import visible to PyInstaller; AppKit is optional
    # for source installs and must never be loaded on other window systems.
    from AppKit import NSEvent, NSEventMaskMagnify

    return NSEvent, NSEventMaskMagnify


def _pointer_is_over(widget):
    if not widget.winfo_ismapped():
        return False
    target = widget.winfo_containing(*widget.winfo_pointerxy())
    while target is not None:
        if target is widget:
            return True
        target = target.master
    return False


def attach_trackpad_zoom(widget, on_magnify):
    """Send signed magnification increments to a Tk widget under the pointer.

    Return an idempotent cleanup callback, or None if Aqua/AppKit is
    unavailable. A truthy on_magnify result suppresses that event only.
    """
    try:
        if widget.tk.call("tk", "windowingsystem") != "aqua":
            return None
        ns_event, mask = _load_appkit()
    except (ImportError, OSError, TclError):
        return None

    monitor = None

    def handle(event):
        try:
            if monitor is not None and _pointer_is_over(widget):
                amount = float(event.magnification())
                if amount and isfinite(amount) and on_magnify(amount):
                    return None
        except TclError:
            # The window may be disappearing while AppKit dispatches.
            pass
        except Exception:
            # Never let a Python callback failure escape into AppKit.
            _LOG.exception("Trackpad magnification callback failed")
        return event

    def detach():
        nonlocal monitor
        token, monitor = monitor, None
        if token is not None:
            ns_event.removeMonitor_(token)

    def on_destroy(event):
        if event.widget is widget:
            detach()

    try:
        monitor = ns_event.addLocalMonitorForEventsMatchingMask_handler_(mask, handle)
        if monitor is not None:
            widget.bind("<Destroy>", on_destroy, add="+")
    except Exception:
        detach()
        _LOG.exception("Could not install local trackpad magnification")
        return None
    return detach if monitor is not None else None
