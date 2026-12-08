# Awesome GeeLark Skill

> 🚀 Manage cloud phones and publish to social media by talking to your AI agent.

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
![Status: Experimental](https://img.shields.io/badge/Status-Experimental-orange.svg)

**“Did yesterday’s Reel go live on all three accounts?”**

You could open each account and check. Or ask your agent. With Awesome GeeLark Skill, it can look up the scheduled posts in [GeeLark](https://www.geelark.com/), check each account, and bring back the links it can verify.

If one post is missing, keep the conversation going.

> “Check what happened on the third account. If the Reel is already there, send me the link. Don’t post it again.”

[Quick start](#quick-start) · [More examples](#more-examples) · [What's inside](#whats-inside)

> [!WARNING]
> **Experimental project.** Start with a test account. Review the accounts, content, timing, and costs before you let an agent act. Apps change, and some steps may need your help.

## ✨ What can you do?

- 📱 **Manage cloud phones.** Create a phone, start it, open an app, and leave it on the screen you need.
- 🎬 **Schedule social posts.** Match each video and caption to the right account and check the scheduled time.
- 👥 **Work across accounts.** Give the agent a list of phones and get a result for each one.
- 🔎 **Check what happened.** Find a published post, investigate a failed task, or pick up an interrupted run without repeating completed work.
- 🌐 **Check proxy usage.** See whether a proxy IP is already assigned to a cloud phone or browser profile in the groups you can access.

<a id="quick-start"></a>

## 🚀 Quick start

You'll need a [GeeLark account](https://www.geelark.com/), Node.js with npm, and an AI agent that can run terminal commands, such as Claude Code, Codex, or OpenClaw. If your agent runs on a remote machine, set it up there.

### 1. Install the CLI and skills

Unzip the download. From the directory containing `awesome-geelark-skill/`, run the commands below. Skip anything you've already installed.

```bash
npm install -g geelark-cli
npx skills@latest add geelark-tech/geelark-cli
npx skills@latest add ./awesome-geelark-skill
```

Choose your agent when prompted. The [official GeeLark CLI skills](https://github.com/GeeLark/geelark-cli/tree/main/skills) teach it individual commands. Awesome GeeLark Skill shows it how to put those commands together and check the result.

<details>
<summary>📁 Prefer to install the skill manually?</summary>

Copy the entire `awesome-geelark-skill/` folder to the location your agent reads. Keep the scripts and references together.

| Agent | Skill location |
|---|---|
| Codex, Cursor, Gemini CLI, Pi, Antigravity CLI, OpenCode, GitHub Copilot | [`.agents/skills/` in your project](https://github.com/vercel-labs/skills/blob/main/docs/agents.md) |
| Claude Code | [`.claude/skills/` in your project](https://code.claude.com/docs/en/skills) |
| OpenClaw | [`skills/` in the active workspace](https://docs.openclaw.ai/tools/skills) |
| Hermes Agent | [`~/.hermes/skills/` for the default profile](https://hermes-agent.nousresearch.com/docs/user-guide/features/skills) |
| Grok Bot | [Save a private skill](https://docs.grok.com/grok-bot/skills-routines-and-automations) on the bot's cloud computer and keep the full folder available. |

</details>

### 2. Connect your GeeLark account

```bash
geelark-cli auth status
```

Already signed in? Skip to step 3. Otherwise, open [GeeHub → API](https://help.geelark.com/API-2f50be7d9e4180358f4ee14f4c958889) in the GeeLark desktop app. Copy your Bearer Token and enter it privately when the CLI prompts you.

```bash
geelark-cli config init
geelark-cli auth status
```

Keep your token out of chat and the skill folder.

### 3. Ask your first question

Open your agent and paste this in.

```text
Use Awesome GeeLark Skill to show me my cloud phones, grouped by status.
Don't start or stop anything.
```

Pick a phone from the list. Now you can ask for it by name.

<a id="more-examples"></a>

## 💬 More examples

Replace the sample names with your own. Each example is a separate request.

### 📱 Get a phone ready

```text
Start Studio-01 and open TikTok. If it isn't installed, install it first.
Stop at the sign-in screen and show me a screenshot. Leave the phone running.
```

### 🎬 Schedule a Reel

```text
Schedule the attached video as an Instagram Reel on Studio-US for
Friday at 6 PM New York time. Use the caption in caption.txt.
Show me the account, scheduled time, and task ID.
```

### 👥 Check three phones at once

```text
Check whether YouTube is installed on Studio-01, Studio-02, and Studio-03.
Show me the version on each phone. Don't install or update anything.
```

### 🔄 Pick up where you left off

```text
We scheduled five posts before the connection dropped.
Check which ones GeeLark accepted and show me what's missing.
Don't submit anything yet.
```

### 🌐 Check a proxy before creating a phone

```text
Is the proxy named London-02 already in use? Check cloud phones and
browser profiles. Tell me which groups you could check.
```

## 🤖 What happens behind the scenes?

For a scheduled Reel, the agent checks the signed-in account, finds a matching GeeLark automation template, prepares the video, and reads back the schedule. When you ask whether it went live, the agent looks for evidence on the intended account. A task ID alone only tells you that GeeLark accepted the request.

If a request times out, the agent checks for an existing task before trying again. If three accounts succeed and one fails, it can focus on the fourth.

## 🛡️ Before you give your agent the keys

- **Deleting a phone or browser profile?** The agent should show you the names, IDs, and possible data loss, then wait for explicit confirmation. This is an [instruction to the agent](SKILL.md#confirm-environment-deletion), not a lock on the CLI.
- **Using a shared workspace?** Keep screenshots, UI trees, and task records in a private folder outside the skill. Redact them before sharing.
- **Connecting over ADB?** Only enable or refresh ADB on a phone you've authorized. The agent can recognize a request automatically, but it still needs permission to change device settings.

<a id="whats-inside"></a>

## 📦 What's inside

| Guide | What it covers |
|---|---|
| [SKILL.md](SKILL.md) | How the agent chooses a workflow |
| [Social publishing](references/social-publishing.md) | Media, captions, scheduling, and publication checks |
| [Social actions](references/social-actions.md) | Likes, comments, follows, and profile edits |
| [New phones](references/new-phone.md) | Proxies, app installation, and startup |
| [Android navigation](references/fast_navigation.md) | Finding controls and checking the screen |
| [Results and recovery](references/cli_workflow.md) | Partial failures, timeouts, and safe retries |

<details>
<summary>🔧 Android setup and offline tests</summary>

For Python-based Android navigation, use Python 3.10 or later with ADB on your PATH. From the skill folder, install the [UI dependencies](requirements-ui.txt) in a virtual environment.

```bash
python3 -m pip install -r requirements-ui.txt
```

The connection helper passes the login code through standard input on the host. Device-side processes may still see the login argument. Use trusted devices. The optional `--refresh-adb` flag changes ADB settings.

Run the offline tests from the skill folder.

```bash
python3 scripts/checks/run_all.py
```

Tested with GeeLark CLI 1.0.32 (command help and offline fixtures only). To verify live compatibility, check the current command help and response fields on a test account.

</details>

## 🔗 Links

[GeeLark](https://www.geelark.com/) · [Help Center](https://help.geelark.com/) · [GeeLark CLI](https://github.com/GeeLark/geelark-cli) · [API documentation](https://github.com/GeeLark/geelark-openapi)

## 📄 License

[Apache License 2.0](LICENSE)

---

**Made with ❤️ and ☕️ by GeeLark**
