"""Check that presentation preferences are local, bounded and persistent."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app.ui.library_preferences import LibraryPreferences, read_preferences, save_preferences


class LibraryPreferencesTests(unittest.TestCase):
    def test_saves_explicit_choices_only_and_recovers_from_invalid_data(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "preferences.json"
            self.assertEqual(read_preferences(path), LibraryPreferences())
            self.assertFalse(path.exists())
            prefs = LibraryPreferences("List", "File size", False)
            save_preferences(path, prefs)
            self.assertEqual(read_preferences(path), prefs)
            self.assertEqual(list(path.parent.iterdir()), [path])
            path.write_text('{"view":"Bad input","sort":"Drive","generated_covers":"false"}')
            self.assertEqual(read_preferences(path), LibraryPreferences("Covers", "Drive", True))
            path.write_text(" " * 10000)
            self.assertEqual(read_preferences(path), LibraryPreferences())
