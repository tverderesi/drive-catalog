import runpy
from pathlib import Path
import unittest
import shutil
import tempfile
from hashlib import sha256

MODULE = runpy.run_path(str(Path(__file__).with_name("rehearse-fresh-window-ci.py")))
read_lines = MODULE["read_lines"]
find_text = MODULE["find_text"]
rendered_rows = MODULE["rendered_rows"]
row_evidence = MODULE["row_evidence"]
control_evidence = MODULE["control_evidence"]
ocr_lines = MODULE["ocr_lines"]
picker_folder_bounds = MODULE["picker_folder_bounds"]
picker_location_bounds = MODULE["picker_location_bounds"]
picker_location_evidence = MODULE["picker_location_evidence"]
choose_fixture = MODULE["choose_fixture"]


class ScreenEvidenceTests(unittest.TestCase):
    def test_parse_and_locate_visible_text(self):
        tsv = (
            "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
            "5\t1\t1\t1\t1\t1\t20\t40\t30\t12\t96\tAdd\n"
            "5\t1\t1\t1\t1\t2\t55\t40\t42\t14\t95\tDrive…\n"
            "5\t1\t2\t1\t1\t1\t10\t80\t40\t14\t96\tCancel\n"
        )
        self.assertEqual(find_text(read_lines(tsv), "Add Drive"), (20, 40, 97, 54))
        self.assertEqual(find_text(read_lines(tsv), "Cancel"), (10, 80, 50, 94))
        self.assertIsNone(find_text(read_lines(tsv), "Open"))
        self.assertIsNone(find_text(read_lines(tsv) * 2, "Cancel"))

    def test_control_fallback_requires_unique_visible_label(self):
        expected = ("Add Drive…", (1089, 115, 1160, 129))
        other = ("Add Drive", (200, 200, 270, 215))
        def no_fallback():
            self.fail("Raw OCR already matched; alternate must not resolve ambiguity")
        self.assertEqual(control_evidence([expected], "Add Drive", no_fallback)[0], expected[1])
        self.assertIsNone(control_evidence([expected, other], "Add Drive", no_fallback)[0])
        self.assertEqual(control_evidence([], "Add Drive", lambda: [expected])[0], expected[1])
        self.assertIsNone(control_evidence([], "Add Drive", lambda: [expected, other])[0])
        self.assertIsNone(control_evidence([], "Add Drive", lambda: [("Search", other[1])])[0])

    @unittest.skipUnless(shutil.which("convert") and shutil.which("tesseract"), "OCR tools unavailable")
    def test_real_ci_capture_recovers_add_drive_button(self):
        # Exact unmodified screenshot from PR #68, failed run 52147244145.
        fixture = Path(__file__).with_name("fixtures") / "native-empty-add-drive.png"
        before = sha256(fixture.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            scaled = Path(tmp) / "ocr.png"
            raw = ocr_lines(fixture, scaled)
            contrast = lambda: ocr_lines(fixture, scaled, contrast=True)
            # Force the missing-raw path independently of OCR version.
            for primary in ([], raw):
                bounds, _ = control_evidence(primary, "Add Drive", contrast)
                self.assertIsNotNone(bounds)
                l, t, r, b = bounds
                self.assertTrue(1056 <= (l + r) // 2 <= 1178 and 105 <= (t + b) // 2 <= 138)
            # The alternate must locate the search placeholder in the same frame.
            self.assertIsNotNone(control_evidence([], "Search title, drive, or path", contrast)[0])
        self.assertEqual(sha256(fixture.read_bytes()).hexdigest(), before)

    def test_picker_requires_exact_unique_folder_row_not_entered_path(self):
        home = ("@ Home", (180, 120, 255, 140))
        cancel = ("Cancel", (1100, 855, 1160, 877))
        folder = ("Fictional Drive", (350, 160, 455, 179))
        entered = ("/tmp/drive-catalog-window-test/Fictional Drive/", (345, 75, 715, 95))
        self.assertIsNone(picker_folder_bounds([home, cancel, entered], "Fictional Drive"))
        self.assertEqual(picker_folder_bounds([home, cancel, folder], "Fictional Drive"), folder[1])
        self.assertIsNone(picker_folder_bounds([home, cancel, folder, folder], "Fictional Drive"))
        self.assertIsNone(picker_folder_bounds([home, folder], "Fictional Drive"))

    @unittest.skipUnless(shutil.which("convert") and shutil.which("tesseract"), "OCR tools unavailable")
    def test_real_ci_capture_rejects_unselected_typed_folder(self):
        # Exact failed screenshot from native CI run 52168365413:
        # the text field shows the path, but Open is disabled and no row is selected.
        fixture = Path(__file__).with_name("fixtures") / "native-folder-path-not-selected.png"
        with tempfile.TemporaryDirectory() as tmp:
            lines = ocr_lines(fixture, Path(tmp) / "ocr.png")
            self.assertIsNotNone(find_text(lines, "Fictional Drive"))
            self.assertIsNone(picker_folder_bounds(lines, "Fictional Drive"))

    def test_picker_must_prove_current_directory_not_only_row(self):
        header = ("Name", (335, 118, 375, 131))
        cancel = ("Cancel", (1100, 855, 1160, 877))
        row = ("Fictional Drive", (350, 145, 455, 162))
        breadcrumb = ("Fictional Drive", (465, 78, 575, 99))
        self.assertIsNone(picker_location_bounds([header, cancel, row], "Fictional Drive"))
        self.assertEqual(picker_location_bounds([header, cancel, breadcrumb], "Fictional Drive"),
                         breadcrumb[1])
        self.assertIsNone(picker_location_bounds([header, breadcrumb], "Fictional Drive"))
        self.assertIsNone(picker_location_bounds([header, cancel, ("/tmp/Fictional Drive/", breadcrumb[1])],
                                                 "Fictional Drive"))

    @unittest.skipUnless(shutil.which("convert") and shutil.which("tesseract"), "OCR tools unavailable")
    def test_real_ci_capture_rejects_folder_row_without_current_directory(self):
        # Exact failed run 52169752355 shows the parent Home breadcrumb and
        # an unselected fixture row. Accepting Open scanned Home, not the fixture.
        fixture = Path(__file__).with_name("fixtures") / "native-home-not-fixture.png"
        with tempfile.TemporaryDirectory() as tmp:
            lines = ocr_lines(fixture, Path(tmp) / "ocr.png")
            self.assertIsNotNone(find_text(lines, "Fictional Drive"))
            self.assertIsNone(picker_location_bounds(lines, "Fictional Drive"))

    @unittest.skipUnless(shutil.which("convert") and shutil.which("tesseract"), "OCR tools unavailable")
    def test_real_current_folder_breadcrumb_recovers_faint_header(self):
        # Exact actual fourth-run screenshot: opened fixture, raw OCR can
        # miss the faint Name header. Same-frame contrast must prove location.
        fixtures = Path(__file__).with_name("fixtures")
        with tempfile.TemporaryDirectory() as tmp:
            scaled = Path(tmp) / "ocr.png"
            fixture = fixtures / "native-fixture-breadcrumb.png"
            raw = ocr_lines(fixture, scaled)
            alternate = lambda: ocr_lines(fixture, scaled, contrast=True)
            for primary in (raw, []):
                result, _ = picker_location_evidence(primary, alternate, "Fictional Drive")
                self.assertIsNotNone(result)
                l, t, r, b = result
                self.assertTrue(440 <= (l+r)//2 <= 560 and 72 <= (t+b)//2 <= 105)
            # Same fallback cannot mistake a visible unselected row for location.
            wrong = fixtures / "native-home-not-fixture.png"
            result, _ = picker_location_evidence(ocr_lines(wrong, scaled),
                                                  lambda: ocr_lines(wrong, scaled, contrast=True),
                                                  "Fictional Drive")
            self.assertIsNone(result)

    def test_chooser_enters_and_verifies_only_isolated_home_fixture_before_open(self):
        calls = []
        row = (350, 160, 455, 179)
        breadcrumb = (465, 78, 575, 99)
        class Screen:
            def control(self, stage, label):
                calls.append((stage, label))
            def wait(self, stage, predicate, *, stable=False, location_name=None):
                self.assert_stable(stable)
                calls.append(stage)
                return predicate([("Home", (180, 120, 255, 140)),
                                  ("Cancel", (1100, 855, 1160, 877)),
                                  ("Name", (335, 118, 375, 131)),
                                  ("Fictional Drive", row if stage == "add-fixture-row" else breadcrumb)])
            def assert_stable(self, stable):
                if not stable:
                    raise AssertionError("Picker layout must be stable before interaction")
            def double_click(self, bounds):
                calls.append(("double", bounds))
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            media = home / "Fictional Drive"
            media.mkdir(parents=True)
            choose_fixture(Screen(), media, {"HOME": str(home)})
            self.assertEqual(calls, [("add-picker-home", "Home"), "add-fixture-row",
                                     ("double", row), "add-fixture-location", ("add-open", "Open")])
            calls.clear()
            with self.assertRaisesRegex(RuntimeError, "isolated Home"):
                choose_fixture(Screen(), Path(tmp), {"HOME": str(home)})
            self.assertEqual(calls, [])

    def test_only_saved_rows_count_not_search_text(self):
        lines = [("Paper Moon.mkv", (1, 10, 90, 20)),
                 ("Drive", (240, 100, 270, 120)),
                 ("Path on drive", (420, 100, 490, 120)),
                 ("North Star", (10, 150, 70, 160)),
                 ("North Star S01E02.mp4", (420, 150, 540, 160)),
                 ("Fictional Drive", (240, 150, 335, 160))]
        self.assertTrue(rendered_rows(lines, ["North Star"], ["Paper Moon.mkv"], False))
        self.assertFalse(rendered_rows(lines, ["Paper Moon.mkv"], [], False))
        self.assertFalse(rendered_rows(lines, ["North Star"], [], True))
        self.assertFalse(rendered_rows(lines, ["North Star"], ["North Star"], False))
        self.assertFalse(row_evidence(lines, lines + [("Paper Moon.mkv", (420, 190, 520, 200))],
                                      ["North Star"], ["Paper Moon.mkv"], False))
        self.assertTrue(row_evidence([], lines, ["North Star"], ["Paper Moon.mkv"], False))

    def test_missing_or_wrong_drive_label_fails_even_if_path_contains_label(self):
        lines = [("Drive", (240, 100, 270, 120)),
                 ("Path on drive", (420, 100, 490, 120)),
                 ("Paper Moon", (10, 150, 90, 160)),
                 ("Fictional Drive/Paper Moon.mkv", (420, 150, 620, 160))]
        self.assertFalse(rendered_rows(lines, ["Paper Moon.mkv"], [], False))
        self.assertFalse(rendered_rows(lines + [("home", (240, 150, 270, 160))],
                                       ["Paper Moon.mkv"], [], False))
        self.assertTrue(rendered_rows(lines + [("Fictional Drive", (240, 150, 340, 160))],
                                      ["Paper Moon.mkv"], [], False))

    @unittest.skipUnless(shutil.which("convert") and shutil.which("tesseract"), "OCR tools unavailable")
    def test_real_wrong_root_result_does_not_pass_row_evidence(self):
        fixture = Path(__file__).with_name("fixtures") / "native-wrong-root-result.png"
        with tempfile.TemporaryDirectory() as tmp:
            scaled = Path(tmp) / "ocr.png"
            raw = ocr_lines(fixture, scaled)
            alternate = ocr_lines(fixture, scaled, row_contrast=True)
            self.assertIsNotNone(find_text(alternate, "Saved 2 files"))
            self.assertIsNotNone(find_text(alternate, "Paper Moon.mkv"))
            self.assertFalse(row_evidence(raw, alternate, ["Paper Moon.mkv", "North Star"], [], True))


if __name__ == "__main__":
    unittest.main()
