# PythonASCIIAuroraTerminal

**Web version:** https://aurora-three.sudarshantechlabs.com

![License: MIT](https://img.shields.io/badge/license-MIT-green) ![Python 3](https://img.shields.io/badge/python-3-blue) ![Terminal](https://img.shields.io/badge/platform-terminal-black)

> Northern lights drawn as coloured ASCII characters over a starry sky, a dark treeline and a frozen lake that mirrors them, right in your terminal.

PythonASCIIAuroraTerminal is a single Python script that turns a terminal into a northern night. Three aurora curtains ripple and fold above a spruce treeline, stars and shooting stars fill the sky, and a frozen lake with snow drifts and cracks reflects it all, every cell a 24-bit coloured character. It is the terminal twin of the ThreeJSASCIIAurora three.js page and needs nothing beyond the Python standard library.

## Screenshots

![PythonASCIIAuroraTerminal screenshot 1](screenshots/screenshot-1.jpg)
![PythonASCIIAuroraTerminal screenshot 2](screenshots/screenshot-2.jpg)
![PythonASCIIAuroraTerminal screenshot 3](screenshots/screenshot-3.jpg)
![PythonASCIIAuroraTerminal screenshot 4](screenshots/screenshot-4.jpg)

## Overview

The scene is worked out once per terminal cell, and each cell is printed as a character picked by what it shows and how bright it is: thin rays for aurora, `M` and `H` for the bright lower edge, `^` and `A` for trees, `~` and `=` for snow. Each character sits on a dim background of its own colour, which gives the soft glow. The aurora's strength drifts over a 32-second loop, from quiet arcs through a breakup surge to active curtains with pink crowns, then fades. A readout bottom-left shows the aurora strength, a kp index and how many stars are visible; the clock and frame rate sit top-right.

## Features

- A 32-second aurora cycle driven by `activity(t)`: quiet arcs at 42% strength, a breakup surge peaking at 3.6 s, active curtains with pink crowns, then a fade.
- Ten glyph classes — sky, stars, rays, the bright lower edge, trees, their reflection, snow, shooting stars and ice cracks — each with eight brightness levels, so the character itself tells you what the cell is showing.
- Every character sits on a dim background of its own colour, which is what gives the glow.
- A frozen lake that mirrors the aurora and the treeline, with ice cracks.
- A live readout: aurora strength, a kp index and the visible star count bottom-left, clock and frame rate top-right.
- Static fields (sky gradient, stars, treeline, ice, snow, cracks) are built once per grid size, so each frame only does the moving work.
- Follows the terminal size and redraws on resize, aiming for 30 frames per second.
- A snapshot mode (`--at`) that prints one frame and exits, so it works in pipes and scripts, plus an off-screen benchmark mode.

## Usage

```sh
git clone https://github.com/SUDARSHANCHAUDHARI/PythonASCIIAuroraTerminal.git
cd PythonASCIIAuroraTerminal
```

```sh
python3 aurora.py                        # run full-screen; Q quits
python3 aurora.py --at 9                 # print one frame at t = 9 s and exit
python3 aurora.py --at 9 --size 120x40   # same, on a 120 x 40 grid
python3 aurora.py --bench 60             # render 60 frames off-screen and print the frame time
```

The full-screen mode follows the terminal size and redraws when the window is resized. A `--at` snapshot prints plain rows with colour codes, so it can be piped or saved to a file; the readout line goes to stderr.

## Keys

| Key | Action |
| --- | --- |
| `Space` | Pause or resume |
| `R` | Restart the 32-second loop |
| `Q` | Quit (`Ctrl+C` works too) |

## Options

| Option | Meaning |
| --- | --- |
| `--at T` | Print one frame at time `T` seconds and exit |
| `--size COLSxROWS` | Grid size for `--at` and `--bench` (default: the terminal size) |
| `--bench N` | Render `N` frames off-screen and print the time per frame |

## Requirements

- Python 3, standard library only. No `pip install`.
- A terminal with 24-bit (truecolor) support, such as iTerm2, kitty, WezTerm, GNOME Terminal or Windows Terminal.
- The full-screen mode needs a POSIX terminal (macOS or Linux). Elsewhere, or when the input is not a terminal, use `--at` for a snapshot.

## How It Works

The noise functions, the `activity(t)` timeline and the ten-class `GLYPHS` table are ported from the shader in the three.js twin, so at the same `t` both show the same aurora percentage and kp index. A terminal cell counts as twice as tall as it is wide (`CELL_ASPECT = 2.0`), which keeps the proportions right. `Scene` builds everything static once per grid size; `render(t)` only computes what moves. The full-screen loop listens for `SIGWINCH` and rebuilds on resize.

## Tech Stack

- **Language**: Python 3, standard library only — no `pip install`, no `requirements.txt`
- **Rendering**: 24-bit ANSI escape codes, one glyph per terminal cell over a dimmed background of the same colour
- **Input**: `termios` and `tty` for cbreak-mode keys; `signal` for `SIGWINCH` resize handling
- **Build**: none

## License

MIT © 2026 Sudarshan Kishor Chaudhari (SudarshanTechLabs) — see [LICENSE](LICENSE).

---

## About

I'm Sudarshan Kishor Chaudhari, a Senior Quality Engineer, Test Automation specialist, and AI systems builder based in Bangkok, Thailand.

I have 13+ years of experience in software quality engineering, working across SaaS, fintech, gaming, web, mobile, cloud, and digital signage platforms. My background combines hands-on test automation with QA leadership, test strategy, CI/CD, release quality, production investigation, and cross-platform validation.

Alongside my professional QA career, I run [SudarshanTechLabs](https://sudarshantechlabs.com/), my independent engineering and product lab where I design, build, test, and ship software across Android, web, AI, cybersecurity, developer tooling, and cross-platform applications.

### What I work on

- ⚙️ **Quality Engineering & Test Automation** — Playwright, Selenium, Cypress, Appium, API testing, automation frameworks, end-to-end testing, CI/CD, release gates, GitHub Actions, risk-based testing, and production validation
- 🤖 **AI Systems & Automation** — AI agents, multi-agent orchestration, MCP servers, AI-assisted QA, prompt tooling, developer workflows, automation systems, and Claude Code plugins
- 📱 **Mobile & Cross-Platform Applications** — Android applications built with Kotlin and Jetpack Compose, Google Play releases, automated build and publishing pipelines, and cross-platform development spanning iOS, web, Windows, and macOS
- 🌐 **Web Applications & Platforms** — Full-stack applications using Next.js, TypeScript, Firebase, Cloudflare, REST APIs, and modern web infrastructure
- 🛠️ **Developer Tooling & CLI Engineering** — Rust, Python, TypeScript, CLI utilities, multi-repository tooling, build automation, release tooling, and engineering productivity systems
- 🛡️ **Cybersecurity & Observability** — Threat detection, log analysis, security auditing, vulnerability assessment, monitoring, and security-focused developer tools
- 📺 **Digital Signage & Device Platforms** — Content validation, playback testing, device compatibility, production investigation, monitoring, and QA across diverse hardware and operating-system environments

My work sits at the intersection of quality engineering, automation, AI, and software development. I approach products with a QA mindset from the beginning: understanding failure modes, designing for testability, automating repetitive work, and building release confidence into the engineering process.

Through SudarshanTechLabs, I also build products and tools from idea to production, covering architecture, development, testing, CI/CD, release automation, monitoring, and ongoing maintenance.

🌐 [sudarshantechlabs.com](https://sudarshantechlabs.com/) · 💼 [LinkedIn](https://linkedin.com/in/sudarshan-chaudhari) · 🐙 [GitHub](https://github.com/SUDARSHANCHAUDHARI) · ✉️ [sunny.sudarshan@gmail.com](mailto:sunny.sudarshan@gmail.com)
