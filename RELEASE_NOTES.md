# Awesome GeeLark Skill · Multi-account publishing and recovery with GeeLark CLI

> “Yesterday’s Reel was scheduled for three accounts. Which ones actually posted it? Send me the links and leave the others alone.”

This update gives your AI agent a way to follow a post from scheduling to publication, account by account. If the connection drops after submission, the agent checks what GeeLark accepted before deciding whether anything needs to run again.

**Upgrading from the [May 8 snapshot of main](https://github.com/GeeLark/awesome-geelark-skill/tree/624de795b8129c17b540fbd12d593ab61f82c706)?** The skill now uses [GeeLark CLI and its official skills](https://github.com/GeeLark/geelark-cli/tree/main/skills). The old Python entry points and `assets/config.json` are no longer used.

## What’s changed

- Schedule posts and verify publication across multiple accounts.
- Resume interrupted tasks without repeating completed work.
- Match requests to official GeeLark automation templates.
- Check proxy usage across cloud phones and browser profiles.
- Verify Android screens during app automation.

## Before you upgrade

**Deletion confirmation has changed.** The previous terminal helper required an interactive confirmation. The new workflow instructs the agent to show the exact cloud phones or browser profiles, explain possible data loss and wait for explicit confirmation. The CLI itself does not enforce this workflow. Review unattended jobs that relied on the old helper.

Install into a clean directory. Keep old credentials, logs and screenshots private and outside the skill. If your scripts call `doctor.py`, `install_app.py` or `phone_manager.py` directly, update those integrations before switching. Review any reliance on automatic balance checks or idle shutdown.

From the directory containing the extracted `awesome-geelark-skill/` folder, run the setup steps you still need.

```bash
npm install -g geelark-cli
npx skills@latest add geelark-tech/geelark-cli
npx skills@latest add ./awesome-geelark-skill
geelark-cli auth status
```

If credentials are missing or invalid, run `geelark-cli config init` privately in your terminal, then check authentication again. Keep tokens out of chat.

## Testing

All 55 offline tests passed on Python 3.10 and 3.15. Tested with GeeLark CLI 1.0.32 using command help and simulated responses. Installation is unpinned. Run `python3 scripts/checks/run_all.py` from the skill folder to repeat the checks. Live device login and publishing still need validation on a test account.

---

**Made with ❤️ and ☕️ by GeeLark**
