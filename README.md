# MiniSkydive · Text and screen control

[简体中文](README.zh-CN.md) · Based on [MiG-NJU/MiniSkydive](https://github.com/MiG-NJU/MiniSkydive)

Enter tasks in the floating bar or submit text to the local service via `POST /v1/input/text`. Screen monitoring, planning, history and on-screen replies work without microphone access.

## Build from source

Configure an OpenAI-compatible vision model with image input using the app or `.env.local`. A remote model receives screenshots.


**Requirements:** macOS 14+ (Apple Silicon recommended), Xcode Command Line Tools (`xcode-select --install`), Python 3.11+ (or `uv`), and any OpenAI-compatible **vision-capable** LLM API.

```bash
git clone https://github.com/liuzhenghang/MiniSkydive.git
cd MiniSkydive

# 1. Install dependencies & build the native macOS app
./install.sh

# 2. Configure your API Base URL, Model & Token (or enter them directly in the App UI)
cp .env.example .env.local

# 3. Launch MiniSkydive
./start_app.sh
```

> On first launch, grant `MiniSkydive` **Accessibility**, and **Screen Recording** permissions in *System Settings → Privacy &amp; Security*. (For ad-hoc signed `.dmg` builds, right-click → **Open** on first launch if macOS Gatekeeper prompts.)

<br />

## Shortcuts &amp; Commands

| Shortcut | Action | Command | Purpose |
| :--- | :--- | :--- | :--- |
| `Esc` | Clear screen ink and exit Draw mode, or stop the current task | `./start_app.sh` | Launch agent &amp; menu bar app |
| `Esc × 2` | Pause screen watch | `./start_app.sh doctor` | Check endpoints &amp; permissions |
| `⌃Space` | Toggle screen watch | `./start_app.sh stop` | Stop app &amp; local runtime |
| `⌥Space` | Toggle control panel | `.venv/bin/pytest -v` | Run test suite |
| `⌥D` | Toggle drawing on screen | `./app/scripts/bundle.sh` | Rebuild the macOS app |

Click the paintbrush on the floating bar (or press `⌥D`) to draw on screen with a Metal pen or marker, change colors, clear ink, or optionally route replies to the bottom caption bar. Explicit `caption` overlays always display in the bottom bar (Liquid Glass on macOS 26, blurred backdrop on macOS 14–15), while standard reply cards keep the default floating bar UX.

Try “Circle this button on screen” for a temporary overlay, or “Draw a circle in Freeform” to draw inside the app. Type “clear ink” to remove the overlay.

<br />

## Plugin &amp; Skill Install

```bash
# Antigravity plugin · Codex / Claude Code / MCP harness skill
./plugin/install_plugin.sh --antigravity
./plugin/install_plugin.sh --codex
./plugin/install_plugin.sh --all
```

See [`plugin/skydive-computer-use/README.md`](plugin/skydive-computer-use/README.md) for MCP JSON / TOML configs.

<br />

## Acknowledgments

We gratefully acknowledge **SkyDive** for its pioneering work and inspiration in macOS computer-use interaction, native overlay design, and desktop agent architecture.

## License

This project is released under the [Apache-2.0 License](LICENSE).
