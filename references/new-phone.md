# Prepare an environment for a target app

Use this workflow to create an environment, prepare the required app and reach the user's target screen. Combine proxy selection, profile creation, group preinstallation, app readiness and navigation.

## Establish the destination

Use the requested platform, app/package and version requirement, device region and Android version, group, proxy criteria and target screen. Reuse a supplied working environment when the user asks to continue it. For a requested new environment, choose only from supported options that fit the target app and the user's scope. Resolve missing inputs when they affect compatibility, cost or the intended account.

Record a unique creation name, group, selected saved proxy ID, returned environment ID, initial and requested final power states, app version and destination. Stop at the specified screen when the task is to prepare an app or registration entry.

## Select a proxy within the requested scope

Members receive access to specific profile groups. Establish the current member's authorized groups and the requested comparison scope before reading inventories. [Members](https://help.geelark.com/Members-59810b22074f4dc08f58cc2e4262a9c8)

For a supplied proxy, check its saved configuration and the user's availability requirements. When an unused IP is required, use the official proxy, phone and browser skills to retrieve complete paginated inventories within the authorized scope.

A completed page sequence covers the identity's visible inventory. If other groups are unconfirmed, report "No usage found in the visible groups checked" and name the groups and profile types. A team-wide conclusion requires confirmed team-wide coverage. If unused across the entire team is a required condition, establish that coverage before selecting the proxy or creating the environment. If coverage remains unavailable, obtain the missing authorized inventory or ask whether the user accepts a narrower scope. Wait for the answer before proceeding with that dependent creation. Pass the inventories to the existing helper.

```python
from scripts.runtime.readiness import rows, proxy_usage, unused_configured_ips

# Use authorized list arguments with any required group filters already applied.
phone_profiles = rows(phone_args, "items")
browser_profiles = rows(browser_args, "items")
coverage = proxy_usage(phone_profiles, browser_profiles)
if coverage["unknown_count"]:
    eligible = None  # Report confirmed matches and incomplete coverage. Do not create.
else:
    saved_proxies = rows(proxy_args, "list")
    eligible = unused_configured_ips(saved_proxies, phone_profiles, browser_profiles)
```

Use the [Python import setup](fast_navigation.md) before running this snippet. For the entire authorized visible scope, the argument lists are `["phone", "list"]`, `["browser", "list"]` and `["proxy", "list"]` respectively. For a narrower scope, apply supported filters first. Keep raw CLI responses inside the Python process. Never paste inventory dumps into chat, logs or the task record.

A missing, null or empty proxy, an unverified hostname or a malformed address counts as unknown. A confirmed match still proves usage. When other rows are unknown, report the count and do not infer availability from a missing match. Exclude a direct connection only after independently confirming that configuration for that profile.

Compare configured IPs. A different port on the same IP still counts as usage. Missing pages or unknown profile proxy configuration limit the conclusion. Current settings cannot establish historical usage by deleted profiles or a dynamic hostname's actual exit IP. A "newly added" requirement also needs a prior saved-proxy ID comparison or the user's supplied proxy ID. Refresh usage before selecting. Handle proxy credentials in private memory.

## Create, prepare and verify

1. **Create and read back.** Use the official phone creation operation with the selected saved proxy and supported device settings. Match the returned ID, unique profile name, group and configuration. If the request times out, query by the unique name before deciding whether another creation is needed.
2. **Start with ownership recorded.** Read the current power state, submit an authorized start when needed, and wait for the matching ID to be ready. Check actual outbound network evidence only when the task requires it and an appropriate check is authorized.
3. **Check preinstallation.** Check team app settings, applicable groups and requested version, then the phone's installation progress. Apps assigned to a group install when its phones start. Wait for an ongoing installation of the required build. Select and install a missing version through the official app skill, then verify platform state and Android package/version. Uploading an app may also require review. [Applications](https://help.geelark.com/Applications-95cfce3d74e443b8a5f57f5123669e60)
4. **Open the target app and page.** Start the exact package and observe the foreground app. Use [Android navigation](fast_navigation.md) when the task needs on-screen interaction. Handle the observed page and its controls. Unexpected permissions, login requirements or ambiguous targets need fresh evidence before deciding how to proceed.
5. **Save and close.** From the observation that matches the requested destination, save the raw XML tree and PNG screenshot, then read back both. Finish with the requested power state and independently verify shutdown when requested. Retain the environment during cleanup. If the user asks to delete it, follow [environment deletion confirmation](../SKILL.md#confirm-environment-deletion).

## Branches and output

A creation result that cannot be matched, a proxy scope that cannot be established, or an app version that is unavailable needs a specific report of what is unresolved. Preserve already-created resources and resume from their known state. [Results and recovery](cli_workflow.md#recover-from-the-observed-state) covers uncertain requests.

Return the environment ID, checked group/proxy scope, requested and observed app versions, verified destination, paired XML/PNG paths and final power state. For timing, separate startup waiting from readiness-to-evidence time using the helpers described in [installation verification](cli_workflow.md#check-group-preinstallation-before-installing).
