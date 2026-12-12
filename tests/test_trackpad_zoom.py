import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.ui.trackpad_zoom import attach_trackpad_zoom


class TrackpadZoomTest(unittest.TestCase):
    def setUp(self):
        self.widget = Mock()
        self.widget.tk.call.return_value = "aqua"
        self.widget.winfo_ismapped.return_value = True
        self.widget.winfo_pointerxy.return_value = (14, 65)
        self.widget.winfo_containing.return_value = self.widget
        self.callback = Mock(return_value=True)
        self.native = Mock()
        self.add = self.native.addLocalMonitorForEventsMatchingMask_handler_
        self.token = self.add.return_value = object()
        self.mask = object()

    def attach(self):
        with patch("app.ui.trackpad_zoom._load_appkit", return_value=(self.native, self.mask)):
            self.detach = attach_trackpad_zoom(self.widget, self.callback)
        self.assertIs(self.add.call_args.args[0], self.mask)
        self.handle = self.add.call_args.args[1]
        self.destroy = self.widget.bind.call_args.args[1]

    def test_signed_deltas_and_passthrough(self):
        self.attach()
        for delta in (0.2, -0.3):
            event = Mock()
            event.magnification.return_value = delta
            self.assertIsNone(self.handle(event))
            self.callback.assert_called_with(delta)
        self.widget.winfo_containing.assert_called_with(14, 65)
        self.callback.return_value = False
        self.assertIs(self.handle(event), event)
        self.callback.reset_mock()
        for delta in (float("nan"), float("inf"), 0):
            event.magnification.return_value = delta
            self.assertIs(self.handle(event), event)
        self.callback.assert_not_called()

    def test_widget_scope_and_destruction(self):
        self.attach()
        event = Mock()
        event.magnification.return_value = 0.1
        child = SimpleNamespace(master=self.widget)
        other = SimpleNamespace(master=None)
        for target in (other, None):
            self.widget.winfo_containing.return_value = target
            self.assertIs(self.handle(event), event)
        self.widget.winfo_containing.return_value = child
        self.widget.winfo_ismapped.return_value = False
        self.assertIs(self.handle(event), event)
        self.callback.assert_not_called()
        self.widget.winfo_ismapped.return_value = True
        self.assertIsNone(self.handle(event))
        self.destroy(SimpleNamespace(widget=child))
        self.native.removeMonitor_.assert_not_called()
        self.destroy(SimpleNamespace(widget=self.widget))
        self.detach()
        self.native.removeMonitor_.assert_called_once_with(self.token)
        self.assertIs(self.handle(event), event)
        self.widget.bind.assert_called_once_with("<Destroy>", self.destroy, add="+")

    def test_running_without_appkit(self):
        with patch("app.ui.trackpad_zoom._load_appkit", side_effect=ImportError) as load:
            self.widget.tk.call.return_value = "x11"
            self.assertIsNone(attach_trackpad_zoom(self.widget, self.callback))
            load.assert_not_called()
            self.widget.tk.call.return_value = "aqua"
            self.assertIsNone(attach_trackpad_zoom(self.widget, self.callback))
            load.assert_called_once()
        self.widget.bind.assert_not_called()


if __name__ == "__main__":
    unittest.main()
