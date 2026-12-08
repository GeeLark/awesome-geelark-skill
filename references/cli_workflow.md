# Results and recovery

Use this workflow to inspect a task, recover a failed step or resume an interrupted run. It also supplies verification methods used by publishing, environment preparation and social actions.

## Establish the current result

Read the task record and the user's requested finish point. Match each action to its environment/account, input and returned task ID. Inspect current official task details before opening devices. Match the environment and schedule, then review status, failure details, logs and available result images. For a status question, report these results. Connect to the device when the requested effect requires further evidence, such as confirming a contact exists.

Tasks can use marketplace templates or custom flows bound to selected cloud phones. Read current task fields and status definitions from the official automation skill. [Automation](https://help.geelark.com/Automaton-b93ed760fada424291afe759a27ff7e3)

## Recover from the observed state

For a cloud phone or browser profile deletion, apply [environment deletion confirmation](../SKILL.md#confirm-environment-deletion) before any retry. In an unattended run, record the pending IDs and leave those environments in place until the user confirms.

| Observation | How to continue |
|---|---|
| A request was accepted and is pending or running | Query the same task ID within bounded waits. Preserve the handle and latest evidence if the process must resume later. |
| A create or submit call timed out without a clear receipt | Query current state or task history using the original environment, unique request name, inputs and schedule. Continue with a uniquely matched result. If duplicates remain possible, resolve that uncertainty before replaying the write. |
| Only part of a batch failed | Keep confirmed results and their IDs. Inspect each failed or uncertain item separately, including any effects that occurred before the failure. |
| A task failed with a known cause | Inspect existing effects, correct the identified cause within authorization, then use the supported retry or replacement path. Check current retry eligibility and resource validity in the official skill. |
| A task reports completion but its effect is absent or unclear | Check the intended account, target and device/platform evidence. Report task status and effect separately. Resume only after establishing which step remains necessary. |
| An app action returned no clear response | Observe the target package and page or changed field before deciding whether to act again. Use the current state as the next starting point. |
| A permission, login or unsupported template requirement blocks progress | Record the current screen or task evidence. Continue independent items and identify the specific missing input or unsupported step. |

A task restart can replay earlier effects. Establish whether a publication, comment, follow or contact write already occurred before retrying. Use the user's existing authorization, and resolve any required change to public content, targets, timing or cost before expanding the operation.

## Check group preinstallation before installing

Check the team app's auto-install setting, group assignment and version, then the target phone's installation progress. Wait for an ongoing installation of the requested version. If the version differs or installation fails, record the state before selecting the next operation. Applications can be assigned to a group for automatic installation when its phones start. [Applications](https://help.geelark.com/Applications-95cfce3d74e443b8a5f57f5123669e60)

When a team app entry is removed, check package absence on the selected device before reporting an uninstall. For a Python device session, pass the connected device to `scripts.runtime.readiness.wait_installed(phone_id, package, version, device)` to wait for platform installation state and Android version agreement.

For new-phone timing, `ready_app_plan(phone_id, package, version, search=app_name)` can overlap readiness polling with exact-version lookup after an authorized start request. Reuse its transient `ready_receipt` only in the same process and exclusive session. Measure readiness-to-evidence time until both target XML and PNG are saved. Report startup waiting separately.

## Match completion evidence to the request

| Requested finish point | Required evidence |
|---|---|
| A schedule has been accepted | Task receipt and read-back matching the intended environment, operation and execution time |
| Content is published | Task result plus evidence identifying the intended content on the intended account, such as its returned share link or relevant platform/device view |
| A social action took effect | Evidence of the specific target's requested state or value |
| An app reached a target screen | Foreground package, matching page controls and the same observation's XML and PNG, both saved and read back |
| A contact is usable | Match the imported name and number in the intended phone's Android user contacts, recording only whether they match |
| Every selected phone opened an app | Per-phone foreground package, with mismatches and unreadable devices reported individually |

## Finish the run

Update each task-record item with the latest observation, evidence and remaining step. If complete, return the requested result and clean up task-owned resources. If unresolved, return completed items, exact pending or failed IDs, last observation and the specific dependency preventing completion. An explicit request to monitor through completion keeps the task active across repeated bounded waits. If a user stop, concrete blocker or execution limit interrupts monitoring, preserve the live task IDs and observed state for resumption. Check task-started devices and temporary processes against their requested final states before finishing.

For example, if one of several publishing tasks failed after uploading, inspect its report and check whether the post exists. Preserve the other tasks' results. Correct and retry only the failed item whose intended effect is confirmed absent.
