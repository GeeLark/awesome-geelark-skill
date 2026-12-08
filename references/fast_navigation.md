# Faster UI navigation without changing the model

For common social media actions, first follow [template selection](../SKILL.md#check-automation-templates-first). Use this navigation workflow when no template fits the requested action or the task requires device-side interaction or verification.

Use `scripts/ui/navigation_session.py` after the CLI-backed ADB connection.
It adapts Artemis's fused observation/action loop and short-flow idea to the
existing uiautomator2 backend. It does not install Artemis or use Gemini.

## Default: fused observations with full evidence

```python
import os
import sys
from pathlib import Path

# In a fresh Python process, set GEELARK_SKILL_ROOT to the trusted extracted folder
# when running outside the skill root. Set phone_id and task_output_dir separately.
root = Path(os.environ.get("GEELARK_SKILL_ROOT", ".")).resolve()
if not (root / "SKILL.md").is_file() or not (root / "scripts/runtime/cli_connection.py").is_file():
    raise RuntimeError("Set GEELARK_SKILL_ROOT to the extracted skill directory")
sys.path.insert(0, str(root))
from tempfile import mkdtemp

import uiautomator2 as u2
from scripts.runtime.cli_connection import connect_phone
from scripts.ui.navigation_session import NavigationSession, Step
from scripts.ui.target_schema import TargetSpec

connection = connect_phone(phone_id)
d = u2.connect(connection["adb_target"])
with NavigationSession(d) as nav:
    current = nav.observe()  # parallel foreground + XML + screenshot
    # Derive selectors and page expectations from observed/task evidence.
    action = Step(
        action="click",
        before=TargetSpec(required_texts=["Search settings", "Battery"]),
        after=TargetSpec(required_texts=["Battery usage", "Battery Saver"]),
        package="com.android.settings",
        selector={"text": "Battery"},
    )
    result = nav.step(action)
    # task_output_dir is the existing private output directory for this task.
    matched = result["observation"]
    target_dir = Path(mkdtemp(prefix="target-", dir=task_output_dir))
    (target_dir / "target.xml").write_text(matched.xml, encoding="utf-8")
    matched.image.save(target_dir / "target.png")
```

The Settings labels above are an example for a previously observed English
test device, not global task defaults. Keep real task selectors and targets in
task data. Each step requires positive before/after evidence and an expected
package. `after_package` supports a known app transition. Click selectors use
exact text, description or resourceId, optionally combined, and must uniquely
match an enabled node in the observed XML. This path does not guess coordinates,
click through missing labels, or dismiss permission dialogs automatically.

Parallel capture keeps the same XML and screenshot content/resolution as serial
capture. It is not atomic: UI can animate between reads. A foreground/XML package
disagreement fails closed; this does not detect every same-package overlay or
animation. Inspect a new observation if image and XML disagree, or when visual
confirmation is needed. `parallel=False` is the serial fallback for a backend
where concurrent requests fail or show no benefit.

The default foreground check asks Android for its focused window on the device;
only a single, well-formed component is accepted. A missing, ambiguous or
unsupported response falls back to the normal u2 query for the rest of that
session. Package/XML agreement and screenshot checks still apply. Use
`fast_focus=False` to force the original path for a backend comparison.

For an app that has just launched, `nav.wait_for_page(package, target)` passively
checks a known destination. When `result["satisfied"]` is true, use the same
save block above with the returned observation. Verify both the raw XML and
the PNG before reporting completion. If saving fails, retry from that observation
while it remains available. If it returns an unexpected package, blocker, or two consecutive
identical non-target page signatures, inspect that returned screenshot and decide
what to do; do not keep waiting blindly or automatically click the page. A stable
loading page can also be handed back. The default is at most four full reads.

## Short flows and state reuse

`nav.run(steps)` executes 1-5 already understood, authorized navigation steps in
one caller invocation. It retains before/after XML checks and a screenshot at
each transition by default, and returns compact intermediate evidence plus the
final observation. This reduces caller/model round trips without assuming the
next page succeeded. This runner has no model calls or autonomous planning.

Only use this for known reversible navigation. Posting, deleting, paying,
permission grants, account/security changes and unknown branching should stay
in individually reviewed operations under the user's actual authorization.
No action is automatically replayed after an uncertain result. A failed target,
package mismatch, blocker, or timeout stops the remaining sequence. Inspect
`nav.last` and acquire fresh evidence before deciding on recovery.

By explicit choice, `run(steps, screenshot_each=False)` captures only XML at
intermediate steps and keeps the final XML and screenshot together. Use only when accessibility
evidence already suffices for that route. This changes intermediate visual
coverage: measure/report its savings separately from equal-evidence gains.
Use full screenshots for visual tasks, ambiguous custom widgets and WebViews.

Reuse one session in one process. The previous observation is reused for up to
15 seconds measured from capture start (`max_state_age`, maximum 30 seconds).
This is a freshness limit, not a guarantee that the screen cannot change.
Call `nav.invalidate()` after any external device action, reconnection or human
interaction. Do not share a session across concurrent writers or import a cached
state from another phone. A new process must observe again.

## Bounds, metrics and validation

`step(timeout=15)` polls immediately after the action, with at most 0.2 seconds
between unsuccessful observations. It does not inject a fixed post-click wait.
Polling timeout is 0-60 seconds; underlying uiautomator2/ADB calls have their own
timeouts and can exceed it. Run live jobs inside a process-level deadline and
keep phone cleanup in the supervising process, based on startup ownership.

Observe timings split foreground, hierarchy, screenshot and total wall time.
Session metrics count observations, screenshots and completed action calls.
Failed calls are exceptions, not successful metric samples. Screenshot/XML data
remains in memory unless the caller saves it; keep task-private artifacts local.

When benchmarking, alternate serial and parallel runs on the same warmed phone,
using the same actions, screenshot settings and target assertions. Report raw
samples and medians; separate connection/startup, AI inference, retries and
reduced screenshot coverage. A few Settings-page samples cannot establish
end-to-end agent performance or multi-app reliability.

Sources for the adapted design: [Artemis](https://github.com/google/artemis),
inspected commit `371aa6df56880643da57b30da936e9812fb0ec66`; its fused device
observation and Flash click sequence motivated this implementation. No upstream
code was copied. The guarded sequence here retains intermediate UI checks.
