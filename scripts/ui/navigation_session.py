"""Model-independent, fused UI observation and guarded short navigation flows.

Use one session/device from one caller. Parallelism is confined to read-only
captures; no background action or automatic replay after uncertain writes.
"""

import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from time import monotonic, sleep
from xml.etree import ElementTree as ET

from scripts.ui.ui_state import parse_ui_xml
from scripts.ui.target_schema import TargetSpec, match_target_state


class NavigationError(RuntimeError):
    pass


class UnstableUI(NavigationError):
    """Foreground and XML are missing or disagree during a transition."""


@dataclass
class Observation:
    state: object
    xml: str
    image: object
    started: float
    finished: float
    timings: dict


@dataclass
class Step:
    action: str
    before: TargetSpec
    after: TargetSpec
    package: str
    selector: dict | None = None
    after_package: str = ""


def _positive(spec):
    return any(str(x).strip() for group in (
        spec.required_texts, spec.required_edit_fields, spec.expected_texts
    ) for x in group)


_FOCUS = re.compile(r"mCurrentFocus=Window\{[a-fA-F0-9]+ u[0-9]+ ([a-zA-Z][\w.]*)/([.\w$]+)\}")


def _focused_component(device):
    """Read only the focused component. Ambiguous displays/overlays use normal u2."""
    try:
        reply = device.shell("dumpsys window displays | grep 'mCurrentFocus='", timeout=5)
        lines = reply.output.strip().splitlines()
        match = _FOCUS.fullmatch(lines[0].strip()) if reply.exit_code == 0 and len(lines) == 1 else None
        if match:
            return {"package": match[1], "activity": match[2]}
    except Exception:
        pass
    return None


class NavigationSession:
    """Reuse a connected u2 device, post-action state and worker pool.

    Timeouts below bound polling, not a blocked underlying u2/ADB request.
    Run live jobs under an outer process timeout with owner-managed cleanup.
    UI and image are near-time observations, never an atomic Android snapshot.
    """

    def __init__(self, device, *, parallel=True, max_state_age=15, fast_focus=True):
        if not 0 < max_state_age <= 30:
            raise ValueError("max_state_age must be in (0, 30]")
        self.d = device
        self.parallel = parallel
        self.fast_focus = fast_focus
        self.max_state_age = max_state_age
        self.pool = ThreadPoolExecutor(max_workers=3)
        self.last = None
        self.metrics = {"observations": 0, "screenshots": 0, "actions": 0}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.pool.shutdown(wait=True)

    def invalidate(self):
        """Call after any external device operation or human interaction."""
        self.last = None

    def _foreground(self):
        if self.fast_focus:
            component = _focused_component(self.d)
            if component is not None:
                return component
            # Avoid paying for a failing fast probe on every later observation.
            self.fast_focus = False
        return self.d.app_current()

    def observe(self, *, screenshot=True):
        self.last = None
        started = monotonic()
        jobs = {"foreground": self._foreground, "hierarchy": self.d.dump_hierarchy}
        if screenshot:
            jobs["screenshot"] = self.d.screenshot

        def timed(fn):
            start = monotonic()
            return fn(), monotonic() - start

        try:
            if self.parallel:
                futures = {key: self.pool.submit(timed, fn) for key, fn in jobs.items()}
                # Drain every reader before a caller can perform an action.
                results, failed = {}, False
                for key, future in futures.items():
                    try:
                        results[key] = future.result()
                    except Exception:
                        failed = True
                if failed:
                    raise NavigationError("Observation failed; no cached state retained")
            else:
                results = {key: timed(fn) for key, fn in jobs.items()}
            current, xml = results["foreground"][0], results["hierarchy"][0]
            root = ET.fromstring(xml)
            nodes = list(root.iter("node"))
            package = current.get("package", "")
            packages = {n.get("package") for n in nodes if n.get("package")}
            if not package or not nodes or (packages and package not in packages):
                raise UnstableUI("Empty or inconsistent UI; obtain fresh evidence")
            picture = results.get("screenshot", (None, 0))[0]
            if screenshot and picture is None:
                raise NavigationError("Screenshot unavailable")
            state = parse_ui_xml(xml, package, current.get("activity", ""))
        except NavigationError:
            raise
        except Exception:
            raise NavigationError("Observation failed; no cached state retained") from None
        finished = monotonic()
        timings = {key: round(value[1], 4) for key, value in results.items()}
        timings["total"] = round(finished - started, 4)
        self.last = Observation(state, xml, picture, started, finished, timings)
        self.metrics["observations"] += 1
        self.metrics["screenshots"] += int(screenshot)
        return self.last

    def observe_ready(self, *, screenshot=True, attempts=3):
        """Cold-start read: retry empty/inconsistent UI only, never replay an action."""
        if not 1 <= attempts <= 4:
            raise ValueError("Use 1-4 observation attempts")
        for i in range(attempts):
            try:
                return self.observe(screenshot=screenshot)
            except UnstableUI:
                if i + 1 == attempts:
                    raise
                sleep(0.2)

    def wait_for_page(self, package, target, *, timeout=12, max_reads=4):
        """Read a known destination with full screenshots; return a different stable
        page to the caller instead of blindly polling it. Does not click or retry actions.
        The deadline bounds scheduling, not an in-flight Android RPC.
        """
        if not package or not _positive(target) or not (0 < timeout <= 60 and 1 <= max_reads <= 12):
            raise ValueError("Expected package, positive target and bounded polling limits required")
        end = monotonic() + timeout
        last_key = None
        for i in range(max_reads):
            try:
                post = self.observe()
            except UnstableUI:
                last_key = None
                if i + 1 == max_reads or monotonic() >= end:
                    raise
            else:
                evidence = match_target_state(post.state, target)
                key = post.state.page_key()
                if post.state.package != package:
                    reason = "unexpected_package"
                elif evidence["blockers"] or evidence["forbidden_texts"]:
                    reason = "blocked"
                elif evidence["satisfied"]:
                    reason = "target"
                elif key == last_key:
                    reason = "inspect_stable_page"
                elif i + 1 == max_reads or monotonic() >= end:
                    reason = "read_limit"
                else:
                    reason = None
                if reason:
                    return {"satisfied": reason == "target", "reason": reason,
                            "observation": post, "evidence": evidence, "reads": i + 1}
                last_key = key
            sleep(min(0.2, max(0, end - monotonic())))
            if monotonic() >= end:
                if self.last is None:
                    raise UnstableUI("UI did not stabilize before the polling deadline")
                return {"satisfied": False, "reason": "read_limit", "observation": self.last,
                        "evidence": evidence, "reads": i + 1}

    def _matches(self, observation, spec, package):
        return (observation.state.package == package
                and match_target_state(observation.state, spec)["satisfied"])

    def _selector(self, selector, observation):
        mapping = {"text": "text", "description": "content-desc", "resourceId": "resource-id"}
        if (not selector or set(selector) - set(mapping)
                or not all(isinstance(v, str) and v.strip() for v in selector.values())):
            raise NavigationError("Use an exact observed text/description/resourceId selector")
        nodes = ET.fromstring(observation.xml).iter("node")
        matches = [n for n in nodes if n.get("enabled", "true") == "true"
                   and all(n.get(mapping[k]) == v for k, v in selector.items())]
        if len(matches) != 1:
            raise NavigationError("Selector absent or ambiguous; inspect the current page")
        return self.d(**selector)

    @staticmethod
    def _validate(step):
        if step.action not in ("click", "back", "home"):
            raise NavigationError("Short flows support click/back/home only")
        if not step.package or not _positive(step.before) or not _positive(step.after):
            raise NavigationError("Every step needs a package and positive before/after evidence")
        if step.action == "click" and not step.selector:
            raise NavigationError("Click needs an observed selector")

    def step(self, step, *, screenshot=True, timeout=15):
        self._validate(step)
        if not 0 <= timeout <= 60:
            raise ValueError("Polling timeout must be between 0 and 60 seconds")
        started = monotonic()
        # Age is measured from the START of acquisition, not its completion.
        if self.last is None or monotonic() - self.last.started > self.max_state_age:
            self.observe(screenshot=False)
        pre = self.last
        if monotonic() - pre.started > self.max_state_age:
            self.invalidate()
            raise NavigationError("Observation took too long; action not executed on stale evidence")
        if not self._matches(pre, step.before, step.package):
            raise NavigationError("Precondition failed; action not executed")
        target = self._selector(step.selector, pre) if step.action == "click" else None
        self.invalidate()
        try:
            if target is not None:
                target.click(timeout=0)
            else:
                self.d.press(step.action)
        except Exception:
            # A lost response may follow a successful click: never replay it.
            raise NavigationError("Action result uncertain; observe before deciding whether to retry") from None
        self.metrics["actions"] += 1
        deadline = monotonic() + timeout
        polls = 0
        while True:
            post = self.observe(screenshot=screenshot)
            polls += 1
            matched = match_target_state(post.state, step.after)
            if self._matches(post, step.after, step.after_package or step.package):
                return {"satisfied": True, "observation": post, "evidence": matched,
                        "polls": polls, "elapsed": round(monotonic() - started, 4)}
            if (post.state.package != (step.after_package or step.package)
                    or matched["blockers"] or matched["forbidden_texts"]):
                raise NavigationError("Unexpected page or blocker after action; flow stopped")
            if monotonic() >= deadline:
                raise NavigationError("Postcondition timed out; action was not replayed")
            sleep(min(0.2, max(0, deadline - monotonic())))

    def run(self, steps, *, screenshot_each=True, timeout=15):
        """One caller round trip, with UI evidence checked at EVERY transition.

        screenshot_each=False is opt-in for already verified accessibility-only
        routes; final screenshot stays mandatory. No model or decision loop here.
        """
        steps = list(steps)
        if not 1 <= len(steps) <= 5:
            raise ValueError("Use 1-5 known, authorized navigation steps")
        for item in steps:
            self._validate(item)
        results = []
        for index, item in enumerate(steps):
            result = self.step(item, screenshot=screenshot_each or index == len(steps) - 1,
                               timeout=timeout)
            # Retain only final image/XML; intermediate evidence stays compact.
            if results:
                results[-1].pop("observation", None)
            results.append(result)
        return {"satisfied": True, "steps": results, "observation": self.last}
