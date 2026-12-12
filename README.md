# f1-pitwall

A race engineer for F1 26. Pitwall reads the game's UDP telemetry, models the
session, and decides what is worth saying. It speaks calls over your headset
and shows them on a second monitor. Pitwall runs on your local network, so no
data leaves your network.

- **Status and known gaps:** [docs/status.md](docs/status.md)
- **Docs site:** https://artsworks.github.io/f1-pitwall/
- **Lessons from live sessions (ADRs):** [docs/adr/](docs/adr/README.md)

## Quick start

Install on a Windows PC with PowerShell:

```powershell
irm https://raw.githubusercontent.com/artsworks/f1-pitwall/main/install/install.ps1 | iex
```

Install on a Mac or Linux server:

```sh
curl -LsSf https://raw.githubusercontent.com/artsworks/f1-pitwall/main/install/install.sh | sh
```

[Read the installation guide](https://pitwall.arthurku.com/install.html).

Mac and Linux servers play speech in the dashboard browser tab only.

Configure UDP telemetry in the game. Open `http://localhost:8000` on the second
monitor. The dashboard goes LIVE when you are on track. To update Pitwall, open
the Pitwall Update shortcut or run `pitwall update`.

[docs/getting-started.md](docs/getting-started.md) has the manual installation, the
game settings, the voice download and troubleshooting.

### Kokoro voice (opt-in)

Kokoro is a local neural voice. On Windows it runs on the NVIDIA GPU when one is available.
[docs/getting-started.md](docs/getting-started.md#natural-voice-kokoro-opt-in) has the setup.

Run these commands from the Pitwall folder:

| Task | Command |
|---|---|
| Start with Kokoro | `uv run --extra kokoro pitwall start` |
| Start with Kokoro and a full recording | `uv run --extra kokoro pitwall start --record full` |
| Reinstall the Kokoro packages | `uv sync --extra kokoro --reinstall-package kokoro-onnx --reinstall-package onnxruntime-gpu` |

`uv sync` without `--extra kokoro` removes the Kokoro packages and the NVIDIA CUDA
libraries, and `uv run --exact` does the same. Pitwall falls back to Piper while
the packages are missing.

A plain `uv run` keeps the Kokoro packages, but it does not install them when
they are missing. Add `--extra kokoro` to `uv run` or `uv sync` to install them
again. `pitwall update` keeps the Kokoro packages when they are installed, and
it installs them when `speech.engine` is `kokoro`.

To type less, add these functions to your PowerShell profile. Replace the path with your
Pitwall folder.

```powershell
function pw { uv run pitwall $args }
function pw-kokoro { uv run --extra kokoro pitwall $args }
function pw-kokoro-reinstall { uv sync --project C:\path\to\f1-pitwall --extra kokoro --reinstall-package kokoro-onnx --reinstall-package onnxruntime-gpu }
```

After this step, `pw-kokoro start --record full` starts Pitwall with Kokoro and a full recording.

### Wheel buttons

Open the game's controls menu and bind a free wheel button to **UDP Action 1**.
A single press acknowledges the last call, and a double press sends a negative.
Hold the button for 2 s to toggle radio silent.
[docs/12-driver-input.md](docs/12-driver-input.md) lists every input.

## What it says today

| Call | When |
|---|---|
| Qualifying | Clean-air release, abort advice, and a push/cool/box/push-now run plan with fuel and battery reminders |
| Race strategy | Plans A/B/C, pit windows, undercut and overcut advice, and safety-car or VSC stop calls |
| Tyres | Out-lap checks, thermal advice, and life from the minimum of worst-corner wear life and the pace cliff |
| Fuel and ERS | Fuel margin, deployment and energy-budget calls |
| Driving and flags | Wing damage, boost left on, yellow flags, lock-ups, spins and slides |

Calls rotate through several phrasings. If you repeat the same mistake, the
engineer gets drier about it, as described in ADR 0008.

Every call is a rule in [`src/pitwall/config/defaults/rules/shared.yaml`](src/pitwall/config/defaults/rules/shared.yaml)
with thresholds in [`thresholds.yaml`](src/pitwall/config/defaults/thresholds.yaml).

### After a session

No steps are required. Pitwall grades sessions at the end and runs upkeep at the next
start. Optional review and learning commands are in
[After a session](docs/getting-started.md#after-a-session).

### Learning loop

Pitwall grades each session when it ends, then refits its track priors and adjusts
rule cooldowns. Your grades override automatic ones, and rule thresholds change only
after you review them. [docs/20-learning-loop.md](docs/20-learning-loop.md) has the
details and explains how to
[contribute your learned values](docs/20-learning-loop.md#contributing-your-learnings).

## Shape of the system

```mermaid
flowchart LR
    game[F1 26<br/>UDP 20777] --> ingest
    ingest --> rec[(recordings/<br/>.f1bin.zst)]
    ingest --> state[session state<br/>10 Hz snapshots]
    state --> rules[rules<br/>YAML, hysteresis]
    rules --> disp[dispatcher<br/>priority, cooldown, budget]
    disp --> log[(decision log<br/>.jsonl)]
    disp --> speech[speech<br/>Piper / OmniVoice / Kokoro]
    disp --> ws[WebSocket 8000] --> ui[dashboard<br/>2nd monitor]
    rec -.replay, same path.-> ingest
```

Recordings replay through the same ingest, state, and rules pipeline. You can
tune and test every rule offline against real sessions instead of driving
another race.

## Recording and replay

Pitwall records every session under `recordings/`, which stays local and git-ignored.
`pitwall replay` runs a recording through the same pipeline as a live session.
[docs/07-replay-and-debug.md](docs/07-replay-and-debug.md) has the details.

## Commands

| Command | What it does | Example |
|---|---|---|
| `pitwall start` | Run live. Listens to game telemetry, makes calls, and speaks them. | `pitwall start` |
| `pitwall doctor` | Check your setup. Tests the UDP port and shows which telemetry arrives. | `pitwall doctor --seconds 10` |
| `pitwall update` | Update Pitwall. Pulls the latest code with git, then syncs dependencies with uv. | `pitwall update` |
| `pitwall replay` | Rerun a recording through the engine to see the calls it makes. | `pitwall replay latest --speed 4 --serve` |
| `pitwall voice` | Manage speech. Lists and downloads voices, pre-renders phrases, and tests audio. | `pitwall voice say "Box this lap"` |
| `pitwall debrief` | Export a session debrief as one HTML file you can open or share. | `pitwall debrief` |

Run `pitwall --help` to list every command and `pitwall <command> -h` for its options
and an example. Run `pitwall --help-all` to list the advanced commands for rule-engine
work: `diff`, `bench`, `rules check`, `propose`, `tune`, `restore` and `trim`.

## Beyond a telemetry dashboard

Gauges show raw numbers. Pitwall adds race judgement. It calculates that an
undercut gains 1.2 seconds or that the front tyres have three laps of pace left.
Most of all, it knows when to stay silent.

- **Record and replay.** Strategy logic is tuned offline against recordings.
- **Rules as data.** Each call is a declarative rule with its own hysteresis,
  cooldown and phrasing, so tuning is a config edit and every rule has a replay test.
- **A mindset you set.** Choose balanced or aggressive to bias pit windows,
  energy, tyre management, and which rival Pitwall watches.

## Documents

**Use**

| Document | Contents |
|---|---|
| [`docs/status.md`](docs/status.md) | What works today, what is next, known gaps |
| [`docs/getting-started.md`](docs/getting-started.md) | Installation, game settings, after-session commands, recording profiles, replay, troubleshooting |
| [`docs/07-replay-and-debug.md`](docs/07-replay-and-debug.md) | Recording format, replay CLI, A/B diffing, live diagnostics |
| [`docs/08-configuration.md`](docs/08-configuration.md) | Settings model, verbosity presets, balanced/aggressive mindset |
| [`docs/20-learning-loop.md`](docs/20-learning-loop.md) | Automatic grading and upkeep, calibration, learned state |
| [`docs/25-report-analysis-prompt.md`](docs/25-report-analysis-prompt.md) | Prompt that turns a `pitwall report` zip with bookmarks into issues, fixes and regression tests |
| [`docs/glossary.md`](docs/glossary.md) | Domain terms covering call, urgency class, mindset, stint, phases, priors, upkeep, and debrief |

**Design**

| Document | Contents |
|---|---|
| [`docs/02-ingestion.md`](docs/02-ingestion.md) | Packets consumed, parser design, pause/flashback, recording format |
| [`docs/03-strategy.md`](docs/03-strategy.md) | Rule format, pace and degradation model, pit loss, race and quali calls |
| [`docs/04-audio-ui.md`](docs/04-audio-ui.md) | Priorities, suppression, speech constraints, WebSocket protocol |
| [`docs/09-performance.md`](docs/09-performance.md) | Co-hosting with the game, stutter causes, budget, and measurement |
| [`docs/12-driver-input.md`](docs/12-driver-input.md) | Wheel button and spacebar inputs for acknowledge and negative |
| [`docs/13-league-multiplayer.md`](docs/13-league-multiplayer.md) | Friends-league target, restricted telemetry, and league preset |
| [`docs/15-dashboard-design.md`](docs/15-dashboard-design.md) | Second-monitor dashboard design, v3 (implemented in `web/`) |
| [`docs/16-debrief-design.md`](docs/16-debrief-design.md) | Session debrief sections, grading, and deferred work |
| [`docs/17-quali-run-plan.md`](docs/17-quali-run-plan.md) | Qualifying run plan and coaching |
| [`docs/18-race-engine.md`](docs/18-race-engine.md) | Race engine, tyre life, degradation priors and persistence |
| [`docs/19-guest-tower.md`](docs/19-guest-tower.md) | Guest timing tower at `/tower` for spectators (design only, not built) |
| [`docs/21-voice-command.md`](docs/21-voice-command.md) | Voice-command design and implementation status |
| [`docs/22-setup-advisor.md`](docs/22-setup-advisor.md) | Setup advisor proposal covering parameter effects, parc fermé matrix, balance signals, rule tables, and learning loop |
| [`docs/23-synthetic-recordings.md`](docs/23-synthetic-recordings.md) | Synthetic recordings from real sessions as rule-learning scenarios |
| [`docs/24-scenario-bench.md`](docs/24-scenario-bench.md) | Replay scenarios with `pitwall bench`, score calls, and compare with a baseline |
| [`docs/26-driver-rating.md`](docs/26-driver-rating.md) | Driver rating from 0 to 1, its components, and where it appears |

**Decisions and reference**

| Document | Contents |
|---|---|
| [`docs/adr/`](docs/adr/README.md) | Architecture decision records from live sessions |
| [`docs/05-roadmap.md`](docs/05-roadmap.md) | Next work, later options, and the M0 to M4 plan history |
| [`docs/reference/f1-26-udp-notes.md`](docs/reference/f1-26-udp-notes.md) | Verified format-2026 packet facts |
| [`docs/research/`](docs/research/) | Research notes on lift and coast, penalty escalation, race end, formation lap, safety-car restarts, team orders, track limits, and weather crossover |
| [`docs/versioning.md`](docs/versioning.md) | Semantic Versioning, PR title rules and the release workflow |

## Licence

GPLv3. See [`LICENSE`](LICENSE).

## Acknowledgements

I develop this repo with [Devin](https://devin.ai) from the Cognition team and [Google Antigravity](https://antigravity.google). These tools helped me realise my vision. What a great year to live in.

## Disclaimer

f1-pitwall is an unofficial project for education and experiments. It is not affiliated with, endorsed by or connected to Formula 1, the FIA or the makers of the F1 games. Formula 1, F1 and related marks are trademarks of their owners. The tool reads the game's UDP telemetry on your own PC. Development and tests use previously recorded and synthetic timing and telemetry data.
