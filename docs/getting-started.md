# Getting started

Run Pitwall on the game PC or on another computer on the same network.

## Install

Install on a Windows PC with PowerShell:

```powershell
irm https://raw.githubusercontent.com/artsworks/f1-pitwall/main/install/install.ps1 | iex
```

Install on a Mac or Linux server:

```sh
curl -LsSf https://raw.githubusercontent.com/artsworks/f1-pitwall/main/install/install.sh | sh
```

[Read the install guide](https://pitwall.arthurku.com/install.html).

### Manual install

Install Git and [uv](https://docs.astral.sh/uv/). `uv` downloads Python 3.12. Run these
commands in PowerShell:

```powershell
winget install --id astral-sh.uv -e   # then reopen PowerShell
winget install --id Git.Git -e        # skip if you already have Git
git clone https://github.com/artsworks/f1-pitwall.git
cd f1-pitwall
uv sync
```

## Update

Use the Pitwall Update launcher, or run `pitwall update`.

## Game settings

**Settings → Telemetry Settings**:

| Setting | Value |
|---|---|
| UDP Telemetry | On |
| UDP Broadcast Mode | Off |
| UDP IP Address | `127.0.0.1` (or this PC's LAN IP) |
| UDP Port | `20777` |
| UDP Send Rate | `30 Hz` |
| UDP Format | `2026` |

## Check, then run

```powershell
pitwall doctor --seconds 30   # while on track: expect "N datagrams, N accepted"
pitwall voice say             # you should hear a radio check
pitwall start                 # ingest + rules + speech + dashboard
```

## Open the dashboard

Open `http://localhost:8000` on the second monitor. You should hear "Pit wall online." at start.

| Page | Shows |
|---|---|
| `/` | The one-screen dashboard: status bar, current call, tyres, fuel and battery, and the strategy or qualifying cards |
| `/v2` | The previous dashboard. Use it if `/` misbehaves during a session |
| `/radio` | The current call and a log of recent calls in large type |
| `/debrief` | Stored sessions, each with a link to its review |

On another device, open `http://<PC-LAN-IP>:8000` and enter the PIN that Pitwall prints at startup.
[Phone radio over HTTPS](getting-started.md#phone-radio-over-https) covers phones.

To check the server from a script, request `/api/health`:

```powershell
irm http://localhost:8000/api/health
```

The response looks like this (`latency` trimmed):

```json
{
  "config_hash": "bf70ccb3",
  "config_error": null,
  "latency": {"tts_ms": {"p50": 0.0, "p99": 0.0, "mean": 0.0}},
  "speaker": "null",
  "packet_age_ms": 261.8,
  "live": true
}
```

`live` is `true` while telemetry arrives. `config_error` shows a bad `settings.yaml` edit.

The dashboard gets its data over a WebSocket at `/ws`. The server sends a `hello` frame first.
The client answers `{"type":"hello","v":1}`, and the server then sends a `snapshot` frame
and a `state` frame 5 times a second (`ui.state_hz`). `v` is the protocol version. It is still 1 with the v2 dashboard.

A session looks like this (payloads trimmed):

```text
server  {"v": 1, "type": "hello", "seq": 76, "payload": {"protocol": 1, "config_hash": "bf70ccb3", "mindset": "balanced", "verbosity": "normal", "review": true, "audio": false}}
client  {"type": "hello", "v": 1}
server  {"v": 1, "type": "snapshot", "seq": 77, "payload": {"live": true, "session_kind": "race", "track": "silverstone", "lap_num": 1, "total_laps": 10, "position": 3, "tyres": {...}, "strategy": {...}, "calls": []}}
server  {"v": 1, "type": "state", "seq": 78, "payload": {...}}
```

If the client sends another `v`, the server closes the socket with code 4001.

## Speech engines

`speech.engine` in `settings.yaml` picks the engine. The default `auto` prefers Kokoro when its model files are installed, then Piper, then `null`. Windows has no built-in speech fallback.

| `speech.engine` | Local speech | Browser audio stream |
|---|---|---|
| `piper` | yes | yes |
| `omnivoice` | yes | yes |
| `kokoro` | yes | yes |
| `null` | no | no |

Mac and Linux servers play speech in the dashboard browser tab only. If an engine fails to load, Pitwall prints a warning and tries its fallback. An unknown engine id prints a warning, and Pitwall uses `auto`. [Configuration](08-configuration.md) lists the fallbacks and the fields for each engine.

## Natural voice (Piper)

Download a Piper neural voice once (~60 MB, into `voices/`, git-ignored). Pitwall
uses the voice automatically when available and plays nothing (`null`) if it cannot load:

```powershell
pitwall voice get                      # default: en_GB-northern_english_male-medium
pitwall voice get en_US-ryan-high      # try others; samples: https://rhasspy.github.io/piper-samples/
pitwall voice warm                     # pre-render common phrases (default 1450)
pitwall voice                          # list installed voices
pitwall voice say --engine piper --voice en_US-ryan-high "Box this lap."
```

`speech.warm_phrases` sets how many phrases `voice warm` pre-renders. The default is 1450.
Lowering it reduces initial warm time (especially on Kokoro and OmniVoice) and disk usage:

```yaml
speech:
  warm_phrases: 50
```

`voice warm` caches startup lines, fixed rule lines, severity and escalation variants,
driver replies, and menu labels. Lines with slots such as `{lap}` cannot be cached. Run
`voice warm --replay latest` to cache lines from a real session. It skips lines with
driver names or measured values, such as gaps and battery levels, because those rarely
repeat. At startup, Pitwall renders the startup lines with the selected engine before it
speaks them.

`voice warm` renders phrases in parallel. `speech.warm_workers` sets how many at once.
Unset, it uses half the logical cores, and at most 4 for OmniVoice and Kokoro.
While it runs, `voice warm` prints its progress and an estimate of the time left.

Pick the default with `speech.piper_voice`. Set speed with `speech.piper_speed`, default
1.3. Try `voice say --speed 1.4`. `speech.rate` and `speech.volume` apply to both engines.
Piper sets each call's tone by priority. P1 is urgent (`speech.tone_urgent_speed` /
`tone_urgent_expression`), P2 is normal, and P3 is calm (`tone_calm_*`). Expression scales
Piper's pitch and energy variation. The default is 1.0.

## Natural voice (OmniVoice, opt-in)

Run the game and Pitwall on the Windows PC. Run OmniVoice's `tts-server` on a Linux PC with a GPU. Pitwall can also run on Linux. Linux Pitwall plays no local audio and streams speech to a browser or phone.

Set these values under `speech`:

```yaml
engine: omnivoice
omnivoice_url: "http://192.168.1.30:8080"
omnivoice_timeout_s: 2.5
omnivoice_wait_s: 5.0
```

Start `tts-server` with `--locked`, `--ref-audio` and `--ref-text`. The server owns the voice, seed and steps. Pitwall sends only the text.

Phrase WAV files live in `voices/.phrases`. The cache key changes when the text, the server model or `radio_click` changes. After you change the voice, seed or steps on the server, delete `voices/.phrases`.

A cold line waits up to `omnivoice_wait_s` (default 5 seconds) for OmniVoice audio. If OmniVoice is slow or fails, Pitwall plays Piper and renders OmniVoice in the background. Later requests play the cached OmniVoice audio. Set `omnivoice_wait_s: 0` to play Piper at once. `omnivoice_timeout_s` is the timeout for the startup check of the server.

Warm common lines or lines from a recording:

```powershell
pitwall voice warm --engine omnivoice
pitwall voice warm --engine omnivoice --replay latest
```

At startup, Pitwall waits for OmniVoice to render the startup lines before it speaks them.
It plays Piper only if that render fails.

`voice warm --engine omnivoice` then prints the OmniVoice render times: min, p50, p95 and max. Warming uses the background path, so these times are the full render times. Use the p95 to choose `omnivoice_wait_s`. A cold line that takes longer than `omnivoice_wait_s` plays Piper instead.

Add `--log-level` before the command to print more detail. `--log-level info` prints OmniVoice render stats every 10 renders. `--log-level debug` also prints each render time and the UDP packet counts every 10 seconds. For example, run `pitwall --log-level debug start`.

The `voices/` directory is git-ignored. Copy `voices/.phrases` to friends who use the same server model and voice settings. Their Pitwall still needs a reachable OmniVoice server. Without one, Pitwall falls back to Piper.

OmniVoice falls back to Piper, then `null`.

## Natural voice (Kokoro, opt-in)

Kokoro is a local neural voice. On Windows it runs on the NVIDIA GPU when one is available.

1. Install the Kokoro extra with `uv sync --extra kokoro`.
2. Download `kokoro-v1.0.onnx` and `voices-v1.0.bin` from https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1.
3. Put both files in `voices/kokoro/`.
4. Set `speech.engine` to `kokoro`.

Run Pitwall with `uv run --extra kokoro pitwall ...`. A plain `uv run` keeps the
extra but does not install it when it is missing. `uv sync` without `--extra
kokoro` removes the extra and the NVIDIA CUDA libraries, and so does `uv run
--exact`. `pitwall update` keeps the extra when it is installed.

Pick a voice with `speech.kokoro_voice`, default `af_heart`. The voice list is at https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md. Set `speech.kokoro_lang` to the espeak language of the voice, default `en-us`. Set speed with `speech.kokoro_speed`, default 1.0.

Set `speech.kokoro_device` to `cpu` to force the CPU. The default `auto` uses the GPU when it is available. To switch back to Piper, set `speech.engine` to `piper`.

On the GPU, Kokoro limits its memory pool to 1024 MB and reaches its full size at startup. If a GPU render fails, Kokoro renders that line on the CPU. After three failed GPU renders in a row, Kokoro stays on the CPU. CPU renders use 4 threads.

On the GPU, `voice warm` renders 128 or more new phrases in worker processes. Each worker loads its own Kokoro session on the GPU. Each worker uses about 1.2 GB of GPU memory. Lower `speech.warm_workers` if the GPU has little memory.

If a render fails, or takes longer than `speech.render_timeout_s`, Pitwall plays the line with Piper when a Piper voice is installed. Otherwise it drops the line.

## Phone radio over HTTPS

The installer offers this step. Otherwise install [mkcert](https://github.com/FiloSottile/mkcert)
and run `pitwall cert` on the Pitwall PC. Use `--ip` to pick the address if the detected one
is wrong.

`pitwall cert` makes `~/.pitwall/phone.pem` and `phone-key.pem` for the PC's LAN address,
trusts the mkcert CA on this computer, and sets `connection.https_cert` and
`connection.https_key` in `~/.pitwall/profile.yaml`. Restart Pitwall afterwards. The
dashboard then only answers on https. Every other device that opens it, including the phone
and the game PC, must trust the `rootCA.pem` that the command prints. The mkcert README
explains the phone-specific steps. The phone must trust the CA for wake lock, service worker
and PWA installation.

Keep `~/.pitwall/phone-key.pem` private. Do not copy or share it. mkcert makes the file
readable by your user only. On a Mac or Linux, `ls -l ~/.pitwall/phone-key.pem` must show
`-rw-------`. If it shows more, run `chmod 600 ~/.pitwall/phone-key.pem`.

`pitwall cert` rewrites the `https_cert` and `https_key` lines in the profile. Comments on
those two lines are removed. Comments on other lines stay.

Open `https://<PC-LAN-IP>:8000/radio`. On the phone, choose **ARM PHONE RADIO** once.
Install the page from the browser menu if desired. Use phone speech when backend speech is
off to avoid duplicate calls. Browsers may suspend speech in background tabs, so keep the
page open and visible. The PWA caches only static assets. Live telemetry still needs a
connection to the PC.

Other devices need the 4-digit PIN that Pitwall prints at startup. The PIN changes on
each start. After 5 wrong tries, a device waits 60 s. This PC needs no PIN unless a proxy
adds `X-Forwarded-For` or `Forwarded`. If a tunnel or port forwarder on this PC serves the
dashboard, set `connection.pin_trust_localhost: false`. This PC then needs the PIN too.
Set `connection.require_pin: false` to disable the PIN. The PIN cookie is sent only over
HTTPS when `connection.https_cert` is set. Do not forward port 8000 to the internet.

## After a session

No action is required after a live session. When it ends, Pitwall grades it and runs
automatic upkeep. Upkeep also runs on each `pitwall start`. Upkeep grades
sessions and rebuilds stint priors once per learning version. It moves invalid
learned values to SQLite quarantine with reasons such as `unknown_track` or
`deg_clamped`. Upkeep also refits track priors and adjusts rule cooldowns.
`pitwall doctor` reports the quarantine count.

When a session ends in the game, Pitwall also writes the session digest to
`~/.pitwall/digests/<uid>.json`. Then it prints the debrief URL in the terminal. If you
stop Pitwall before the session ends, Pitwall does not write the digest or print the URL.

Open `http://localhost:8000/debrief` to list stored sessions, newest first. Each row links
to its debrief, where you can grade calls. `/debrief/latest` opens the newest session.

The list collapses sessions without usable laps into one line below the table. Select that
line to show them. A session has no usable laps when it has 0 laps, or when it has fewer
than 3 laps and did not end in the game. Synthetic sessions always stay in the table.

These commands are optional:

| Command | Purpose |
|---|---|
| `pitwall sessions` | List stored sessions, newest first |
| `pitwall debrief --session latest` | Export a session review as HTML |
| `pitwall stats --learned` | Show learned values and their sources |
| `pitwall calibrate` | Fit track values now (upkeep also runs this fit) |
| `pitwall evaluate` | Compare calls-on and calls-off sessions |
| `pitwall propose` | Write threshold candidates for review |
| `pitwall cleanup` | Delete old recordings, learning packs and caches. Lists them and asks first |
| `pitwall digest` | Write the digest for a session that did not end in the game, or ingest external recordings |

Use `pitwall digest <paths...>` when importing recordings from elsewhere. Use
`pitwall digest --session <uid>` for a live session that you stopped before it ended. You
do not need to edit SQLite.

Cleanup lists files older than 5 days by default. Use `--days` to change the age.
Cleanup keeps recordings until that exact file has been imported. Another file with
the same session ID is not enough. It also keeps files changed after import and files
written within the last hour. Check the list before confirming deletion.
To also delete old recordings that are not learned yet, add `--include-unlearned`.
Pitwall cannot learn from a recording after you delete it.
Cleanup also removes a `.f1bin` copy when its `.f1bin.zst` sibling has identical data and both
files are at least an hour old.
In `learnings/`, cleanup removes dated `learning-YYYY-MM-DD.json` packs older than `--days`
and leftover `.tmp` files. It never removes `learning-latest.json` or `track_ledger.jsonl`.

### Reclaim disk space

1. Run `pitwall cleanup --days 1 --learn`. Cleanup learns recordings older than
   `--days` and at least an hour old. It skips live recordings, then lists what it can delete.
2. If you also want to delete recordings that Pitwall cannot learn, run `pitwall cleanup --days 1 --include-unlearned`.

When cleanup keeps unlearned recordings, it prints `learn them` and `delete anyway` commands.
Run `pitwall digest recordings/` to learn recordings without planning a cleanup.

Recordings named `session_0000000000000000_*` have no session UID. Digest reports
`recording did not contain a session UID` for them and does not learn them. Cleanup
deletes them only with `--include-unlearned`. You can also delete them by hand.
Cleanup never deletes split archives (`.zip.*` files) or decision logs such as
`balanced.decisions.jsonl`. Delete those by hand.

## Recording

| Command | Use |
|---|---|
| `pitwall start` | `lite` profile: normal play, ~35 MB per 3 h |
| `pitwall start --record full` | every packet at 30 Hz, for debugging and tuning |
| `pitwall start --record minimal` / `off` | smallest useful capture / none |

Files land in `recordings/` as `.f1bin.zst` + `.f1idx`; they stay on your PC and are
never committed ([ADR 0005](adr/0005-recordings-never-committed.md)). It is safe to delete
them while pitwall is stopped.

Personal state (SQLite database, digests, profile, track overlays and certificates) lives in
`~/.pitwall`, outside git and shared by every checkout. The `recordings/`, `learnings/` and
`voices/` folders sit in the install directory (the Pitwall folder), and git ignores them. The
`pitwall` command keeps them there from any folder you run it in.

List recordings, newest first:

```powershell
pitwall recordings
```

Commands that take a recording (`replay`, `stats`, `report`, `digest`, `tune`,
`calibrate`, `diff` and `trim`) accept any of these:

- nothing or `latest`, for the newest recording
- the `#` from `pitwall recordings`, such as `1` for the one before the newest
- a file name in `recordings/`, with or without `.f1bin` or `.f1bin.zst`
- a path

The command prints the file it picked. Replay offline:

```powershell
pitwall replay --speed 4 --serve          # newest recording
pitwall replay 2 --from-lap 10            # third newest, from lap 10
```

`--from-lap` uses the `.f1idx` file next to the recording. Pitwall rebuilds that file
when it is missing or older than the recording.

## Troubleshooting

- **Doctor shows 0 datagrams**: set the in-game IP to `127.0.0.1`, restart the game after changing telemetry settings, and allow UDP 20777 through Windows Firewall (doctor prints the `netsh` commands).
- If the dashboard says STALE, Pitwall has received no fresh telemetry for over 1 s.
  You may be in a menu, paused, or the game may not be sending.
  Run `pitwall doctor --seconds 30` while you drive to check.
- **`winget` is not recognised**: use Astral's installer for uv. Run
  `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`.
  `ByPass` applies to that one command only.
- **`uv` is not recognised after the installation**: close and reopen PowerShell to load the new PATH.
- **No speech**: run `pitwall voice say`, which prints the error. `--engine piper` uses the
  downloaded voice, and `--engine omnivoice` uses the configured OmniVoice server.
- **Robotic voice**: run `pitwall voice get`, then restart `pitwall start`.
