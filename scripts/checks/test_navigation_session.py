"""Behavioral checks: blocked pages, ambiguous clicks, stale state and failures."""
import threading
import unittest
from unittest.mock import patch
from scripts.ui.navigation_session import NavigationSession, NavigationError, Step
from scripts.ui.target_schema import TargetSpec


def spec(text):
    return TargetSpec(required_texts=[text])


class Device:
    def __init__(self):
        self.page = "Root"
        self.clicks = 0
        self.dumps = 0
        self.shots = 0
        self.broken = False
        self.ambiguous = False
        self.uncertain = False
        self.no_transition = False

    def app_current(self):
        return {"package": "settings", "activity": self.page}

    def dump_hierarchy(self):
        self.dumps += 1
        if self.broken:
            return "bad xml"
        node = f'<node package="settings" text="{self.page}" enabled="true" />'
        return "<hierarchy>" + node * (2 if self.ambiguous else 1) + "</hierarchy>"

    def screenshot(self):
        self.shots += 1
        return self.page

    def __call__(self, **selector):
        return self

    def click(self, timeout):
        self.clicks += 1
        if self.uncertain:
            raise RuntimeError("private device error")
        if not self.no_transition:
            self.page = "Battery"

    def press(self, action):
        self.page = "Root"


def click():
    return Step("click", spec("Root"), spec("Battery"), "settings", {"text": "Root"})


class Tests(unittest.TestCase):
    @unittest.skipUnless(__import__("os").name == "posix", "POSIX permissions")
    def test_private_ui_save_replaces_link_without_writing_through_it(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from scripts.ui.ui_state import UIState
        with TemporaryDirectory() as folder:
            original = Path(folder) / "original"
            original.write_text("untouched")
            dest = Path(folder) / "state.json"
            dest.symlink_to(original)
            UIState(visible_texts=["example"]).save(dest)
            self.assertEqual(original.read_text(), "untouched")
            self.assertEqual(dest.stat().st_mode & 0o777, 0o600)
            self.assertIn("example", dest.read_text())

    def test_parallel_readers_overlap(self):
        d = Device()
        barrier = threading.Barrier(3, timeout=2)
        for name in ("app_current", "dump_hierarchy", "screenshot"):
            fn = getattr(d, name)
            def wrapped(fn=fn):
                barrier.wait()
                return fn()
            setattr(d, name, wrapped)
        with NavigationSession(d) as s:
            self.assertIsNotNone(s.observe().image)

    def test_reuses_postcondition_as_next_precondition(self):
        d = Device()
        with NavigationSession(d) as s:
            s.observe()
            result = s.run([click(), Step("back", spec("Battery"), spec("Root"), "settings")])
            self.assertTrue(result["satisfied"])
            self.assertEqual(d.dumps, 3)
            self.assertEqual(d.shots, 3)

    def test_tree_route_retains_final_screenshot(self):
        d = Device()
        with NavigationSession(d) as s:
            s.run([click(), Step("back", spec("Battery"), spec("Root"), "settings")], screenshot_each=False)
            self.assertEqual(d.shots, 1)
            self.assertIsNotNone(s.last.image)

    def test_stale_state_is_refreshed(self):
        d = Device()
        with NavigationSession(d) as s:
            s.observe()
            s.last.started -= 31
            s.step(click())
            self.assertEqual(d.dumps, 3)

    def test_invalid_xml_fails_closed(self):
        d = Device()
        with NavigationSession(d) as s:
            s.observe()
            d.broken = True
            with self.assertRaises(NavigationError):
                s.observe()
            self.assertIsNone(s.last)

    def test_slow_capture_cannot_authorize_click(self):
        d = Device()
        with NavigationSession(d) as s:
            original = s.observe
            def slow(**kwargs):
                result = original(**kwargs)
                result.started -= 31
                return result
            with patch.object(s, "observe", side_effect=slow):
                with self.assertRaisesRegex(NavigationError, "stale evidence"):
                    s.step(click())
            self.assertEqual(d.clicks, 0)

    def test_wrong_page_prevents_action(self):
        d = Device()
        d.page = "Other"
        with NavigationSession(d) as s:
            with self.assertRaises(NavigationError):
                s.step(click())
        self.assertEqual(d.clicks, 0)

    def test_duplicate_selector_prevents_action(self):
        d = Device()
        d.ambiguous = True
        with NavigationSession(d) as s:
            with self.assertRaises(NavigationError):
                s.step(click())
        self.assertEqual(d.clicks, 0)

    def test_uncertain_action_not_replayed(self):
        d = Device()
        d.uncertain = True
        with NavigationSession(d) as s:
            with self.assertRaisesRegex(NavigationError, "uncertain"):
                s.step(click())
            self.assertIsNone(s.last)
        self.assertEqual(d.clicks, 1)

    def test_timeout_stops_remaining_flow(self):
        d = Device()
        d.no_transition = True
        with NavigationSession(d) as s:
            with self.assertRaisesRegex(NavigationError, "timed out"):
                s.run([click(), click()], timeout=0)
        self.assertEqual(d.clicks, 1)

    def test_negative_only_target_rejected(self):
        d = Device()
        with NavigationSession(d) as s:
            step = click()
            step.after = TargetSpec(forbidden_texts=["error"])
            with self.assertRaises(NavigationError):
                s.step(step)
        self.assertEqual(d.clicks, 0)

    def test_blocker_stops_flow(self):
        d = Device()
        with NavigationSession(d) as s:
            step = click()
            step.after.blockers = ["Battery"]
            with self.assertRaisesRegex(NavigationError, "blocker"):
                s.run([step, click()])
        self.assertEqual(d.clicks, 1)

    def test_package_mismatch_is_not_success(self):
        d = Device()
        with NavigationSession(d) as s:
            step = click()
            step.after_package = "other"
            with self.assertRaises(NavigationError):
                s.step(step)

    def test_failed_reader_drained_before_return(self):
        d = Device()
        done = threading.Event()
        def screenshot():
            done.set()
            return "picture"
        d.screenshot = screenshot
        d.app_current = lambda: 1 / 0
        with NavigationSession(d) as s:
            with self.assertRaises(NavigationError):
                s.observe()
            self.assertTrue(done.is_set())
            self.assertIsNone(s.last)



class KnownDestinationTests(unittest.TestCase):
    def test_known_destination_returns_same_full_screenshot(self):
        dev=Device()
        with NavigationSession(dev) as nav:
            r=nav.wait_for_page("settings",spec("Root"))
            self.assertTrue(r["satisfied"])
            self.assertIs(r["observation"],nav.last)
            self.assertEqual((dev.shots,dev.dumps,dev.clicks),(1,1,0))

    def test_stable_non_target_returns_for_inspection(self):
        dev=Device()
        with NavigationSession(dev) as nav:
            r=nav.wait_for_page("settings",spec("Other"))
            self.assertEqual((r["reason"],r["reads"],dev.clicks),("inspect_stable_page",2,0))

    def test_other_package_with_matching_text_is_not_success(self):
        dev=Device()
        with NavigationSession(dev) as nav:
            r=nav.wait_for_page("expected",spec("Root"))
            self.assertFalse(r["satisfied"])
            self.assertEqual((r["reason"],r["reads"]),("unexpected_package",1))


if __name__ == "__main__":
    unittest.main()
