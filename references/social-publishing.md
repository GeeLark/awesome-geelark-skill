# Publish supplied content to selected accounts

Use this workflow for immediate or scheduled publication to one or more accounts. Combine account resolution, app readiness, media preparation, automation and outcome verification.

## Establish the publication items

Use the supplied accounts, platforms, media, captions, settings and execution times. Resolve names to exact environment IDs using the official phone or browser skill. A phone profile identifies the device environment. Confirm the intended signed-in social account from available evidence when that mapping is uncertain.

Build one item per intended account/content combination. Reuse a supplied mapping. Resolve ambiguous media-to-account assignments and missing timezones before submission. If the user asks only for a draft or an accepted schedule, make that the finish point.

Useful task-record fields are environment ID, expected account, platform, asset reference, approved text/settings, local execution time and timezone, method, task ID and result evidence. Keep private asset locations in the task directory.

## Compose the execution

1. **Choose the template.** Follow [template selection](../SKILL.md#check-automation-templates-first). Read the selected command's current help and official reference for required inputs, app variant, output options and template behavior. Use an existing custom flow only when its supported parameters and effects match the item. [Automation](https://help.geelark.com/Automaton-b93ed760fada424291afe759a27ff7e3)
2. **Check app readiness.** Check the target app and any template-specific version requirement. On a newly started phone, check group preinstallation before issuing another install. Use [installation verification](cli_workflow.md#check-group-preinstallation-before-installing) when device evidence is needed. Open the phone when the selected operation or requested verification requires it.
3. **Prepare media for the selected path.** Reuse an accessible asset when it meets the template's requirements. For a local file, choose the official file or library operation appropriate to the execution time, and use its returned resource as the template expects. The Library stores cloud media that can be selected for automation or downloaded to phones. Its upload does not establish that the media is already present on a device. Check current retention and resource validity against the scheduled run. [Library](https://help.geelark.com/Library-1c20be7d9e41800a8535ea943b930bd4)
4. **Resolve the schedule.** Convert the user's time and timezone to the command's required timestamp units. Read back the intended local time and the stored scheduled time. If a requested time has passed or conflicts with the supplied timezone, resolve that condition before submitting.
5. **Submit and retain the mapping.** Submit each authorized item using the selected official command. Inspect the business and item-level results, and record each returned task ID immediately. A batch can partially succeed. An uncertain response goes to [recovery](cli_workflow.md#recover-from-the-observed-state) before another submission.
6. **Verify to the requested finish point.** For scheduling, match each accepted task to its environment and time. For actual publication, track task details and use the returned share link or relevant platform/device evidence to confirm the intended content and account. If a task reports completion but publication cannot be confirmed, report that evidence gap. When a target page is used for verification, save its matched XML and PNG. Bound each poll and wait, and retain task IDs for recovery. When the user requests monitoring through publication, keep checking until the requested result is verified, the user stops the work, a concrete blocker occurs or an applicable execution limit is reached. Record the pending state when interruption requires resumption.

## Branches and output

A template that changes the approved text or adds unrequested actions fails the selection check. If no route supports the requested settings, identify the unsupported setting and resolve it before publication. When only some items fail, retain successful task mappings and recover the failed or uncertain items individually.

Return a compact result table with account/environment, content identifier, scheduled time, task ID, observed task status, publication evidence and any unresolved item. Include only the evidence needed for the requested finish point.

For example, with supplied clips and captions for selected Instagram and YouTube accounts, resolve the account-to-environment mapping, select the corresponding publishing templates, prepare media once where reusable, submit the mapped items and verify each result separately.
