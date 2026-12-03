# PythonASCIIAuroraTerminal Repository Instructions

## Scope

PythonASCIIAuroraTerminal is a single Python script, `aurora.py`, that draws the aurora scene in a terminal with 24-bit ANSI colour. It uses only the Python 3 standard library and has no build step. Do not add third-party packages, a `requirements.txt`, a packaging setup or a curses dependency unless the project owner explicitly asks.

## Behavior contracts

- `activity(t)` drives the whole show on a 32 s loop. Strength is exactly 0.42 in the quiet arcs (aurora 42%, kp 2) and the surge peaks at 3.6 s. The formulas and the `GLYPHS` table (10 classes, 8 brightness levels each) match the three.js page in `ThreeJS/ThreeJSASCIIAurora/index.html`; if one changes, change the other. At the same time `t` both show the same aurora % and kp (the star count depends on the grid size).
- A terminal cell counts as twice as tall as it is wide (`CELL_ASPECT = 2.0`). Static fields (sky gradient, stars, treeline, ice, snow, cracks) are built once per grid size in `Scene`; `render(t)` only does the per-frame work.
- `--at T` prints one frame to stdout as plain rows (no cursor positioning), prints the readout line (`aurora N%   kp K   stars S`) to stderr, and exits 0. `--size COLSxROWS` sets the grid for `--at` and `--bench`; a malformed size is a usage error.
- The full-screen mode needs an interactive POSIX terminal. Without one it exits with `aurora.py needs an interactive terminal (use --at T for a snapshot)` instead of a traceback.
- `Space` pauses, `R` restarts, `Q` quits. On any exit, including `Ctrl+C`, the terminal is restored: colours reset, cursor shown, alternate screen left, and the saved terminal mode put back.
- The full-screen mode redraws on `SIGWINCH` (terminal resize) and aims for 30 frames per second.
- Keep the current look. Change it only when asked, one part at a time.

## Verification

Byte-compile the script and render a snapshot before committing:

```sh
python3 -m py_compile aurora.py
python3 aurora.py --at 9 --size 100x30 > /tmp/asciiaurora-at9.txt   # exit 0, 30 rows; stderr: aurora 100%   kp 6   stars 63
python3 aurora.py --at 0 --size 100x30 > /dev/null                  # exit 0; stderr: aurora  42%   kp 2   stars ...
```

`py_compile` writes `__pycache__/`, which Git ignores. Look at the snapshot with `cat /tmp/asciiaurora-at9.txt` in a truecolor terminal. The interactive mode (keys, resize, terminal restore) does not show up in these checks; ask the owner to run `python3 aurora.py` and confirm it.

## Repository safety

- Use `SUDARSHANCHAUDHARI <sunny.sudarshan@gmail.com>` for Git operations.
- Stage files explicitly; do not use `git add .`.
- Never commit `.env*`, credentials, private keys, host-local state, or generated caches.
- This repository is **public**: the project owner approved public visibility on 2026-12-04. Everything committed here is world-readable, so never add anything that should not be.
- Do not add GitHub Actions workflows.
