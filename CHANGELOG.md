# Changelog

This project follows [Semantic Versioning 2.0.0](https://semver.org) with the 0.x rule. While the version is 0.x, a breaking change bumps MINOR instead of MAJOR.

The release workflow writes entries after 0.1.0 from the Conventional Commit PR titles on `main`. The 0.1.0 entry was written by hand.

## Unreleased

- `speech.engine: "sapi"` is removed. Pitwall prints an unknown-engine warning and resolves the engine with `auto` (Piper if its voice is installed, else null). `auto` no longer picks SAPI on Windows, and `speech.voice` is gone.
- Dashboard v3 is the `/` page, with a new layout for the race, the safety car, qualifying, cool-down and the pit board. The previous dashboard stays at `/v2`.
- The cool-down payload gains `cool.fuel_need_laps`, the fuel a push lap needs.
- Short races plan the first stop near half distance on tracks whose track file has degradation values. Sprints and races of 5 laps or fewer plan no stop. Safety-car stops and spin laps no longer break the plan.

<!-- version list -->

## v0.66.0 (2026-12-21)

### Bug Fixes

- **dispatcher**: Satisfy mypy types in submit and spoken_this_lap
  ([#210](https://github.com/artsworks/f1-pitwall/pull/210),
  [`df93435`](https://github.com/artsworks/f1-pitwall/commit/df93435ddb8e3516e2e8916107c9d335e33919c3))

### Chores

- **deps**: Bump the github-actions group across 1 directory with 2 updates
  ([#209](https://github.com/artsworks/f1-pitwall/pull/209),
  [`be4299e`](https://github.com/artsworks/f1-pitwall/commit/be4299e3e7385c22efd94e0707e103ae5a7eaa69))

### Documentation

- Add GA4 with Consent Mode v2 and public site event tracking
  ([`9790b69`](https://github.com/artsworks/f1-pitwall/commit/9790b691334f7ff19935c56d17ade094b923baf4))

- Add race strategy tightening plan and minimalist engineering principles
  ([#210](https://github.com/artsworks/f1-pitwall/pull/210),
  [`df93435`](https://github.com/artsworks/f1-pitwall/commit/df93435ddb8e3516e2e8916107c9d335e33919c3))

- **readme**: Add Google Antigravity acknowledgement and tighten prose
  ([#210](https://github.com/artsworks/f1-pitwall/pull/210),
  [`df93435`](https://github.com/artsworks/f1-pitwall/commit/df93435ddb8e3516e2e8916107c9d335e33919c3))

### Features

- **strategy**: Phase 1 pit authority, atomic dispatcher, and in-lap muting
  ([#210](https://github.com/artsworks/f1-pitwall/pull/210),
  [`df93435`](https://github.com/artsworks/f1-pitwall/commit/df93435ddb8e3516e2e8916107c9d335e33919c3))

- **strategy**: Phase 2 true-rival battle intelligence and 3-car trains
  ([#211](https://github.com/artsworks/f1-pitwall/pull/211),
  [`5b014e2`](https://github.com/artsworks/f1-pitwall/commit/5b014e24300d47d68e9b7959b3e8bb2611553567))

- **strategy**: Phase 3 unified push-vs-save and hazard arbitration
  ([#212](https://github.com/artsworks/f1-pitwall/pull/212),
  [`8d96cb8`](https://github.com/artsworks/f1-pitwall/commit/8d96cb8155669e7a115386967d32336e178696c6))

- **strategy**: Phase 4 coaching and setup single-voice dedup
  ([#213](https://github.com/artsworks/f1-pitwall/pull/213),
  [`46c65d3`](https://github.com/artsworks/f1-pitwall/commit/46c65d38207067767d98cec7ddcbd24ee048f9ea))


## v0.65.0 (2026-12-03)

### Features

- **ui**: Polish dashboard v3 UX, responsive fallbacks, and boxed rows
  ([#207](https://github.com/artsworks/f1-pitwall/pull/207),
  [`04e59b9`](https://github.com/artsworks/f1-pitwall/commit/04e59b95cf8574841f6fe5c0bccb0ccba96bfab8))


## v0.64.0 (2026-12-01)

### Bug Fixes

- **voice**: Refine spoken quantization, restore callout precision, and fix WavSpeaker test races
  ([#204](https://github.com/artsworks/f1-pitwall/pull/204),
  [`3b42e61`](https://github.com/artsworks/f1-pitwall/commit/3b42e61d36e925559d487fc7b210df039bfe43bc))

### Features

- **audio**: Add speech normalization, padding, and Kokoro prosody wrapper
  ([#204](https://github.com/artsworks/f1-pitwall/pull/204),
  [`3b42e61`](https://github.com/artsworks/f1-pitwall/commit/3b42e61d36e925559d487fc7b210df039bfe43bc))

- **voice**: Optimize spoken quantization and warm budget under 1500
  ([#204](https://github.com/artsworks/f1-pitwall/pull/204),
  [`3b42e61`](https://github.com/artsworks/f1-pitwall/commit/3b42e61d36e925559d487fc7b210df039bfe43bc))

- **voice**: Quantize spoken slots and expand cacheable warm phrases
  ([#203](https://github.com/artsworks/f1-pitwall/pull/203),
  [`48313a2`](https://github.com/artsworks/f1-pitwall/commit/48313a2333dc52cf463b1dd6c4a5d11382769d2c))

### Performance Improvements

- **ci**: Fix fuel_target expectation and optimize test-fast and test-replay
  ([#204](https://github.com/artsworks/f1-pitwall/pull/204),
  [`3b42e61`](https://github.com/artsworks/f1-pitwall/commit/3b42e61d36e925559d487fc7b210df039bfe43bc))


## v0.63.1 (2026-12-01)

### Bug Fixes

- **win32**: Type 64-bit kernel32 priority handles and isolate auto_engine test
  ([#202](https://github.com/artsworks/f1-pitwall/pull/202),
  [`8138fed`](https://github.com/artsworks/f1-pitwall/commit/8138fed0554226643d32946abceda51474a7e989))

### Chores

- **deps**: Bump the github-actions group with 2 updates
  ([#201](https://github.com/artsworks/f1-pitwall/pull/201),
  [`ae332ec`](https://github.com/artsworks/f1-pitwall/commit/ae332ec784e72ecf8242042126b88f6f5aedf4bf))


## v0.63.0 (2026-11-24)

### Bug Fixes

- **engine**: Count stop penalties once in the SC position guard
  ([#200](https://github.com/artsworks/f1-pitwall/pull/200),
  [`bd82e14`](https://github.com/artsworks/f1-pitwall/commit/bd82e1406376fb303fdd5a0e934410b85e4cb696))

- **web**: Release empty radio metadata space
  ([#199](https://github.com/artsworks/f1-pitwall/pull/199),
  [`661474c`](https://github.com/artsworks/f1-pitwall/commit/661474cdc2cc05bef8edf69c38505c10a1a2b18e))

- **web**: Retain tyre and menu space on short displays
  ([#199](https://github.com/artsworks/f1-pitwall/pull/199),
  [`661474c`](https://github.com/artsworks/f1-pitwall/commit/661474cdc2cc05bef8edf69c38505c10a1a2b18e))

### Chores

- **web**: SWF(polish) refine dashboard radio and car readability
  ([#199](https://github.com/artsworks/f1-pitwall/pull/199),
  [`661474c`](https://github.com/artsworks/f1-pitwall/commit/661474cdc2cc05bef8edf69c38505c10a1a2b18e))

### Code Style

- **web**: Refine dashboard radio and labelled car cards
  ([#199](https://github.com/artsworks/f1-pitwall/pull/199),
  [`661474c`](https://github.com/artsworks/f1-pitwall/commit/661474cdc2cc05bef8edf69c38505c10a1a2b18e))

### Features

- Shared pit decision with cancel semantics and fuel finish guard
  ([#200](https://github.com/artsworks/f1-pitwall/pull/200),
  [`bd82e14`](https://github.com/artsworks/f1-pitwall/commit/bd82e1406376fb303fdd5a0e934410b85e4cb696))


## v0.62.0 (2026-11-24)

### Bug Fixes

- Correct SC stop verdict inputs and refresh stale box calls
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

- Hold the SC two-stop fallback to a fresh set per stint
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

- Hold two-stop stints to usable tyre life, gate search on eligible survivors
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

- Keep the VSC ending through the resume event, grade damage stops after a non-survivor
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

- No safety car pick when the current set survives and is not slower
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

- Store the final race lap so hindsight sees a finish
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

### Chores

- Add pre-commit hooks running ruff check and format
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

### Code Style

- Apply ruff format to test_plans.py ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

### Documentation

- Correct default warm phrase count to 170
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

- Correct kokoro extras behaviour for uv run and uv sync
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

- Note the pre-commit ruff hooks in agent notes
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

- Plan the safety car verdict (v4) ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

- Record the safety car takeover and its replay batch
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

### Features

- Grade safety car rows on pace when the set reaches the flag
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

- Grade safety car verdict rows in hindsight (phase 2)
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

- Learn an offset on sc_survive_min from safety car row grades
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

- Let the verdict own a pending Plan C and hide BOX NOW without a due stop
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

- Log the safety car verdict in shadow (phase 1)
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

- Lower sc_survive_min to 0.60 balanced and 0.45 aggressive
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

- Rain gate and penalty seconds in the safety car verdict, count stops made under SC
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

- Render queued speech ahead of playback, report slow renders
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

- Safety car verdict decides the stop, Plan C and the stay-out call
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

- Safety car verdict decides the stop, with hindsight grading and ladder card
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

- Show the safety car ladder on the dashboard and debrief (phase 3)
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))

### Refactoring

- Name the safety car verdict record record_only instead of shadow
  ([#198](https://github.com/artsworks/f1-pitwall/pull/198),
  [`2baaebc`](https://github.com/artsworks/f1-pitwall/commit/2baaebcf5ff4c1897e5a89082ea84288a95da88e))


## v0.61.0 (2026-11-21)

### Features

- **audio**: Render Kokoro voice warm in worker processes, one CUDA session each
  ([#195](https://github.com/artsworks/f1-pitwall/pull/195),
  [`5f57530`](https://github.com/artsworks/f1-pitwall/commit/5f5753054af8177cd0991875cd9c3bc1e626fbaa))


## v0.60.6 (2026-11-21)

### Bug Fixes

- **engine**: Keep the state feed alive after an error, report tick errors and time session-end
  learning ([#193](https://github.com/artsworks/f1-pitwall/pull/193),
  [`5d79d70`](https://github.com/artsworks/f1-pitwall/commit/5d79d703cb4602e2d844291e0a6ebc075e5743a7))


## v0.60.5 (2026-11-21)

### Bug Fixes

- **server**: Abort evicted clients whose close stalls and keep on-loop Hub calls in order
  ([#192](https://github.com/artsworks/f1-pitwall/pull/192),
  [`13b4f3b`](https://github.com/artsworks/f1-pitwall/commit/13b4f3be0b0d70e73fec913d9b6c7f6803170200))

- **server**: Run Hub calls on the event loop and close clients with 64 unsent frames
  ([#192](https://github.com/artsworks/f1-pitwall/pull/192),
  [`13b4f3b`](https://github.com/artsworks/f1-pitwall/commit/13b4f3be0b0d70e73fec913d9b6c7f6803170200))


## v0.60.4 (2026-11-21)

### Bug Fixes

- **audio**: Clear stale P1 urgency, cap stuck renders, time out provisional audio and apply render
  timeout to OmniVoice ([#191](https://github.com/artsworks/f1-pitwall/pull/191),
  [`7cd2bb0`](https://github.com/artsworks/f1-pitwall/commit/7cd2bb069b13d5c510e37e1f95080fd7aed6f5eb))

- **audio**: Time out stuck renders, fall back to Piper and report speech health
  ([#191](https://github.com/artsworks/f1-pitwall/pull/191),
  [`7cd2bb0`](https://github.com/artsworks/f1-pitwall/commit/7cd2bb069b13d5c510e37e1f95080fd7aed6f5eb))

### Chores

- Format tests/test_metrics.py ([#191](https://github.com/artsworks/f1-pitwall/pull/191),
  [`7cd2bb0`](https://github.com/artsworks/f1-pitwall/commit/7cd2bb069b13d5c510e37e1f95080fd7aed6f5eb))

### Testing

- **audio**: Wait for late renders to finish before the stuck-render recovery check
  ([#191](https://github.com/artsworks/f1-pitwall/pull/191),
  [`7cd2bb0`](https://github.com/artsworks/f1-pitwall/commit/7cd2bb069b13d5c510e37e1f95080fd7aed6f5eb))


## v0.60.3 (2026-11-21)

### Bug Fixes

- **voice**: Auto engine prefers Kokoro when its model files exist
  ([#194](https://github.com/artsworks/f1-pitwall/pull/194),
  [`a2631cd`](https://github.com/artsworks/f1-pitwall/commit/a2631cdc4b3ffcec94e45029011d688fdf33c843))

### Code Style

- **tests**: Ruff format test_metrics.py ([#194](https://github.com/artsworks/f1-pitwall/pull/194),
  [`a2631cd`](https://github.com/artsworks/f1-pitwall/commit/a2631cdc4b3ffcec94e45029011d688fdf33c843))

- **tests**: Wrap long parametrize line ([#194](https://github.com/artsworks/f1-pitwall/pull/194),
  [`a2631cd`](https://github.com/artsworks/f1-pitwall/commit/a2631cdc4b3ffcec94e45029011d688fdf33c843))


## v0.60.2 (2026-11-21)

### Bug Fixes

- **audio**: Cap Kokoro GPU memory, retry failed GPU renders on the CPU and key the phrase cache on
  audio settings
  ([`93eb2b3`](https://github.com/artsworks/f1-pitwall/commit/93eb2b3fe9479768d8daa4d26582a1a4e54707e8))

### Chores

- Add backend budget metrics and bench --profile; record that native code is not needed
  ([`cd22fc7`](https://github.com/artsworks/f1-pitwall/commit/cd22fc7817965d66d1399ea0d3cfe7294890b416))

### Documentation

- Prune history and architecture docs, add glossary and link guard
  ([#190](https://github.com/artsworks/f1-pitwall/pull/190),
  [`171372f`](https://github.com/artsworks/f1-pitwall/commit/171372f7cac15c7d58744bd6cebd0958e66a0a5c))


## v0.60.1 (2026-11-19)

### Bug Fixes

- **strategy**: Keep stop limit for named plans after damage in short races
  ([#189](https://github.com/artsworks/f1-pitwall/pull/189),
  [`80a50ac`](https://github.com/artsworks/f1-pitwall/commit/80a50ac702892e2d66cb1bc355658e0e6b002967))

- **strategy**: Log in-lap box call suppression
  ([#189](https://github.com/artsworks/f1-pitwall/pull/189),
  [`80a50ac`](https://github.com/artsworks/f1-pitwall/commit/80a50ac702892e2d66cb1bc355658e0e6b002967))

- **strategy**: Plan short-race stops from race-length scaled track-file deg priors
  ([#189](https://github.com/artsworks/f1-pitwall/pull/189),
  [`80a50ac`](https://github.com/artsworks/f1-pitwall/commit/80a50ac702892e2d66cb1bc355658e0e6b002967))

- **strategy**: Raise confirmed pace loss when slow laps worsen
  ([#189](https://github.com/artsworks/f1-pitwall/pull/189),
  [`80a50ac`](https://github.com/artsworks/f1-pitwall/commit/80a50ac702892e2d66cb1bc355658e0e6b002967))

- **strategy**: Stop double-counting stack delay in owed safety-car stops
  ([#189](https://github.com/artsworks/f1-pitwall/pull/189),
  [`80a50ac`](https://github.com/artsworks/f1-pitwall/commit/80a50ac702892e2d66cb1bc355658e0e6b002967))

### Code Style

- **strategy**: Apply ruff format to pitwindow
  ([#189](https://github.com/artsworks/f1-pitwall/pull/189),
  [`80a50ac`](https://github.com/artsworks/f1-pitwall/commit/80a50ac702892e2d66cb1bc355658e0e6b002967))

### Documentation

- **mockups**: Add dashboard redesign mockups
  ([#189](https://github.com/artsworks/f1-pitwall/pull/189),
  [`80a50ac`](https://github.com/artsworks/f1-pitwall/commit/80a50ac702892e2d66cb1bc355658e0e6b002967))

### Testing

- **rules**: Set result_status and on-road podium in finish rule test
  ([#189](https://github.com/artsworks/f1-pitwall/pull/189),
  [`80a50ac`](https://github.com/artsworks/f1-pitwall/commit/80a50ac702892e2d66cb1bc355658e0e6b002967))

- **strategy**: Cover short-race radio and stop summaries
  ([#189](https://github.com/artsworks/f1-pitwall/pull/189),
  [`80a50ac`](https://github.com/artsworks/f1-pitwall/commit/80a50ac702892e2d66cb1bc355658e0e6b002967))


## v0.60.0 (2026-11-17)

### Bug Fixes

- **audio**: Put the kokoro_onnx type ignore on the line mypy reports
  ([#188](https://github.com/artsworks/f1-pitwall/pull/188),
  [`62f99d8`](https://github.com/artsworks/f1-pitwall/commit/62f99d852baaa00fc81a81f1ffa72d52eb7af8d8))

- **cli**: Grade the session-end digest with the current thresholds
  ([#188](https://github.com/artsworks/f1-pitwall/pull/188),
  [`62f99d8`](https://github.com/artsworks/f1-pitwall/commit/62f99d852baaa00fc81a81f1ffa72d52eb7af8d8))

- **debrief**: Trust a rival's known safety-car status in the clean lap mean
  ([#188](https://github.com/artsworks/f1-pitwall/pull/188),
  [`62f99d8`](https://github.com/artsworks/f1-pitwall/commit/62f99d852baaa00fc81a81f1ffa72d52eb7af8d8))

- **debrief**: Use the dashboard font and add gaps between stacked cards
  ([#188](https://github.com/artsworks/f1-pitwall/pull/188),
  [`62f99d8`](https://github.com/artsworks/f1-pitwall/commit/62f99d852baaa00fc81a81f1ffa72d52eb7af8d8))

### Documentation

- **readme**: Acknowledge Devin ([#188](https://github.com/artsworks/f1-pitwall/pull/188),
  [`62f99d8`](https://github.com/artsworks/f1-pitwall/commit/62f99d852baaa00fc81a81f1ffa72d52eb7af8d8))

### Features

- **debrief**: Add a driver comparison section with team labels for human rivals
  ([#188](https://github.com/artsworks/f1-pitwall/pull/188),
  [`62f99d8`](https://github.com/artsworks/f1-pitwall/commit/62f99d852baaa00fc81a81f1ffa72d52eb7af8d8))

- **debrief**: Restyle the debrief and index in the dashboard redesign language
  ([#188](https://github.com/artsworks/f1-pitwall/pull/188),
  [`62f99d8`](https://github.com/artsworks/f1-pitwall/commit/62f99d852baaa00fc81a81f1ffa72d52eb7af8d8))

- **debrief**: Session-end debrief link, pit-board restyle and driver comparison
  ([#188](https://github.com/artsworks/f1-pitwall/pull/188),
  [`62f99d8`](https://github.com/artsworks/f1-pitwall/commit/62f99d852baaa00fc81a81f1ffa72d52eb7af8d8))

- **debrief**: Write the digest and print the debrief URL at session end, collapse empty sessions in
  the index ([#188](https://github.com/artsworks/f1-pitwall/pull/188),
  [`62f99d8`](https://github.com/artsworks/f1-pitwall/commit/62f99d852baaa00fc81a81f1ffa72d52eb7af8d8))

### Testing

- **db**: Pin the calls_mode relabel test to its migration index
  ([#188](https://github.com/artsworks/f1-pitwall/pull/188),
  [`62f99d8`](https://github.com/artsworks/f1-pitwall/commit/62f99d852baaa00fc81a81f1ffa72d52eb7af8d8))


## v0.59.2 (2026-11-17)

### Bug Fixes

- **cli**: Print progress details during pitwall update
  ([`15e7218`](https://github.com/artsworks/f1-pitwall/commit/15e7218adb7bf6817e411d4e1d4f794851b60b98))


## v0.59.1 (2026-11-17)

### Bug Fixes

- **update**: Install the kokoro extra when the profile selects kokoro
  ([#187](https://github.com/artsworks/f1-pitwall/pull/187),
  [`3df0886`](https://github.com/artsworks/f1-pitwall/commit/3df088678eb61b8ddb1033f889312c3d4991c77e))

- **update**: Keep syncing when the profile cannot be loaded
  ([#187](https://github.com/artsworks/f1-pitwall/pull/187),
  [`3df0886`](https://github.com/artsworks/f1-pitwall/commit/3df088678eb61b8ddb1033f889312c3d4991c77e))


## v0.59.0 (2026-11-17)

### Bug Fixes

- **update**: Keep the kokoro extra on pitwall update
  ([#186](https://github.com/artsworks/f1-pitwall/pull/186),
  [`64f5c19`](https://github.com/artsworks/f1-pitwall/commit/64f5c19deff6a64a2745f574e2d956968cad96b8))

### Continuous Integration

- **pages**: Grant actions: read to the Pages workflow
  ([#185](https://github.com/artsworks/f1-pitwall/pull/185),
  [`42b29e0`](https://github.com/artsworks/f1-pitwall/commit/42b29e005fcaa8e2532d4c4d9c4521c283e17f6d))

- **pages**: Remove pages.yml, Pages deploys from the main branch /docs
  ([#185](https://github.com/artsworks/f1-pitwall/pull/185),
  [`42b29e0`](https://github.com/artsworks/f1-pitwall/commit/42b29e005fcaa8e2532d4c4d9c4521c283e17f6d))

- **pages**: Remove the duplicate Pages workflow
  ([#185](https://github.com/artsworks/f1-pitwall/pull/185),
  [`42b29e0`](https://github.com/artsworks/f1-pitwall/commit/42b29e005fcaa8e2532d4c4d9c4521c283e17f6d))

### Documentation

- Slim the README and move details into docs
  ([`f2d2706`](https://github.com/artsworks/f1-pitwall/commit/f2d2706d2b521879be054820181d27776588a338))

- **mockup**: Add v2 vs v3 dashboard mockup and link it from the site
  ([#184](https://github.com/artsworks/f1-pitwall/pull/184),
  [`ade2898`](https://github.com/artsworks/f1-pitwall/commit/ade2898e041599ce0f87c921e5e82832180f23e3))

- **readme**: Add kokoro start and reinstall commands
  ([#186](https://github.com/artsworks/f1-pitwall/pull/186),
  [`64f5c19`](https://github.com/artsworks/f1-pitwall/commit/64f5c19deff6a64a2745f574e2d956968cad96b8))

### Features

- **audio**: Add kokoro speech engine with af_heart default
  ([#186](https://github.com/artsworks/f1-pitwall/pull/186),
  [`64f5c19`](https://github.com/artsworks/f1-pitwall/commit/64f5c19deff6a64a2745f574e2d956968cad96b8))

- **audio**: Add kokoro speech engine with CUDA on Windows
  ([#186](https://github.com/artsworks/f1-pitwall/pull/186),
  [`64f5c19`](https://github.com/artsworks/f1-pitwall/commit/64f5c19deff6a64a2745f574e2d956968cad96b8))

- **audio**: Default kokoro voice to af_heart with en-us
  ([#186](https://github.com/artsworks/f1-pitwall/pull/186),
  [`64f5c19`](https://github.com/artsworks/f1-pitwall/commit/64f5c19deff6a64a2745f574e2d956968cad96b8))

### Testing

- Add learning guards, trace-seeded Brazil race and synthetic quali run-plan tests
  ([#183](https://github.com/artsworks/f1-pitwall/pull/183),
  [`ee4a7a5`](https://github.com/artsworks/f1-pitwall/commit/ee4a7a587ff605e36089efd880734d63a13f6cab))

- Fix Windows-only and home-state test failures
  ([#186](https://github.com/artsworks/f1-pitwall/pull/186),
  [`64f5c19`](https://github.com/artsworks/f1-pitwall/commit/64f5c19deff6a64a2745f574e2d956968cad96b8))


## v0.58.0 (2026-11-14)

### Bug Fixes

- **dashboard**: Fix v3 findings from the replay pass
  ([#182](https://github.com/artsworks/f1-pitwall/pull/182),
  [`12bc560`](https://github.com/artsworks/f1-pitwall/commit/12bc56017e2ca54859332388e70708ca4b0268f3))

### Features

- **dashboard**: Add dashboard v3 at / and keep v2 at /v2
  ([#182](https://github.com/artsworks/f1-pitwall/pull/182),
  [`12bc560`](https://github.com/artsworks/f1-pitwall/commit/12bc56017e2ca54859332388e70708ca4b0268f3))


## v0.57.1 (2026-11-13)

### Bug Fixes

- **engine**: Re-export action_bits from its new module
  ([#181](https://github.com/artsworks/f1-pitwall/pull/181),
  [`332207a`](https://github.com/artsworks/f1-pitwall/commit/332207a14c119fa95cbc18fa4970563106e22e9e))

- **input**: Rebind UDP buttons on config reload
  ([#181](https://github.com/artsworks/f1-pitwall/pull/181),
  [`332207a`](https://github.com/artsworks/f1-pitwall/commit/332207a14c119fa95cbc18fa4970563106e22e9e))


## v0.57.0 (2026-11-13)

### Bug Fixes

- **audio**: Keep WAV params when applying volume gain
  ([#174](https://github.com/artsworks/f1-pitwall/pull/174),
  [`3aac794`](https://github.com/artsworks/f1-pitwall/commit/3aac794fef6caf8044fdd72426dedfa35d84e53f))

- **config**: Ignore unknown _bit keys when yielding the volume bit
  ([#174](https://github.com/artsworks/f1-pitwall/pull/174),
  [`3aac794`](https://github.com/artsworks/f1-pitwall/commit/3aac794fef6caf8044fdd72426dedfa35d84e53f))

- **config**: Label volume steps relative to the first step
  ([#174](https://github.com/artsworks/f1-pitwall/pull/174),
  [`3aac794`](https://github.com/artsworks/f1-pitwall/commit/3aac794fef6caf8044fdd72426dedfa35d84e53f))

- **config**: Let profile Action 10 bindings disable the default volume cycle
  ([#174](https://github.com/artsworks/f1-pitwall/pull/174),
  [`3aac794`](https://github.com/artsworks/f1-pitwall/commit/3aac794fef6caf8044fdd72426dedfa35d84e53f))

- **engine**: Reset volume level when speech.volume_steps reloads
  ([#174](https://github.com/artsworks/f1-pitwall/pull/174),
  [`3aac794`](https://github.com/artsworks/f1-pitwall/commit/3aac794fef6caf8044fdd72426dedfa35d84e53f))

### Chores

- **deps**: Bump amannn/action-semantic-pull-request
  ([#179](https://github.com/artsworks/f1-pitwall/pull/179),
  [`59e97eb`](https://github.com/artsworks/f1-pitwall/commit/59e97eb9d5ea4833d3f3370781e695e5bb1e9cfb))

### Features

- **input**: Cycle speech volume on UDP Action 10 with a status-bar chip
  ([#174](https://github.com/artsworks/f1-pitwall/pull/174),
  [`3aac794`](https://github.com/artsworks/f1-pitwall/commit/3aac794fef6caf8044fdd72426dedfa35d84e53f))

### Testing

- **audio**: Include live volume in broadcaster fixture
  ([#174](https://github.com/artsworks/f1-pitwall/pull/174),
  [`3aac794`](https://github.com/artsworks/f1-pitwall/commit/3aac794fef6caf8044fdd72426dedfa35d84e53f))


## v0.56.0 (2026-11-07)

### Chores

- **deps**: Bump astral-sh/setup-uv ([#175](https://github.com/artsworks/f1-pitwall/pull/175),
  [`e0518de`](https://github.com/artsworks/f1-pitwall/commit/e0518dec7a6806424d40fb103ef973212a9c84da))

### Features

- **tracks**: Promote learned overlays from the 2026-11-05 pack
  ([#177](https://github.com/artsworks/f1-pitwall/pull/177),
  [`aedc616`](https://github.com/artsworks/f1-pitwall/commit/aedc616be93cad92c12ac105f2bd54d9f1abb142))


## v0.55.0 (2026-11-07)

### Features

- **tracks**: Add script to promote learned track overlays without an agent session
  ([#176](https://github.com/artsworks/f1-pitwall/pull/176),
  [`d567d43`](https://github.com/artsworks/f1-pitwall/commit/d567d4338fc9d521e30910d9ebd7ed8429a25b30))


## v0.54.0 (2026-11-05)

### Features

- **bench**: Move source recordings to recordings-bench/ and keep them out of cleanup
  ([`4c9dcf7`](https://github.com/artsworks/f1-pitwall/commit/4c9dcf7c5f99287a63f926f7fce45dd65e3594f4))


## v0.53.0 (2026-11-03)

### Chores

- **mypy**: Check as linux so winsound ignores match CI
  ([#172](https://github.com/artsworks/f1-pitwall/pull/172),
  [`a2b01f0`](https://github.com/artsworks/f1-pitwall/commit/a2b01f015c1fa566236de1a00d22b439f469c5b3))

### Documentation

- Bring status.md up to v0.52.0 ([#171](https://github.com/artsworks/f1-pitwall/pull/171),
  [`240565b`](https://github.com/artsworks/f1-pitwall/commit/240565b4d431277c260b099c6fc4fb6ea3af5c3b))

- Revamp landing and install pages, update status.md
  ([#171](https://github.com/artsworks/f1-pitwall/pull/171),
  [`240565b`](https://github.com/artsworks/f1-pitwall/commit/240565b4d431277c260b099c6fc4fb6ea3af5c3b))

- Revamp landing capability sections and distinguish install paths
  ([#171](https://github.com/artsworks/f1-pitwall/pull/171),
  [`240565b`](https://github.com/artsworks/f1-pitwall/commit/240565b4d431277c260b099c6fc4fb6ea3af5c3b))

- Trim status.md to capability areas and link the changelog
  ([#171](https://github.com/artsworks/f1-pitwall/pull/171),
  [`240565b`](https://github.com/artsworks/f1-pitwall/commit/240565b4d431277c260b099c6fc4fb6ea3af5c3b))

### Features

- **strategy**: Predict rejoin position and traffic per candidate pit lap
  ([#172](https://github.com/artsworks/f1-pitwall/pull/172),
  [`a2b01f0`](https://github.com/artsworks/f1-pitwall/commit/a2b01f015c1fa566236de1a00d22b439f469c5b3))


## v0.52.0 (2026-11-02)

### Bug Fixes

- Drop confidence gate from neutralisation box calls
  ([#166](https://github.com/artsworks/f1-pitwall/pull/166),
  [`c40e162`](https://github.com/artsworks/f1-pitwall/commit/c40e162dab3c0c7e9751ea3957fcee4f4706de51))

- Gate neutralization pit calls and reprice Plan C
  ([#166](https://github.com/artsworks/f1-pitwall/pull/166),
  [`c40e162`](https://github.com/artsworks/f1-pitwall/commit/c40e162dab3c0c7e9751ea3957fcee4f4706de51))

- Price stops at green loss once VSC ending shows
  ([#166](https://github.com/artsworks/f1-pitwall/pull/166),
  [`c40e162`](https://github.com/artsworks/f1-pitwall/commit/c40e162dab3c0c7e9751ea3957fcee4f4706de51))

### Features

- Handle VSC endings and safety car escalation
  ([#166](https://github.com/artsworks/f1-pitwall/pull/166),
  [`c40e162`](https://github.com/artsworks/f1-pitwall/commit/c40e162dab3c0c7e9751ea3957fcee4f4706de51))

- Price VSC stops correctly and call the cheap stop when a VSC turns into a safety car
  ([#166](https://github.com/artsworks/f1-pitwall/pull/166),
  [`c40e162`](https://github.com/artsworks/f1-pitwall/commit/c40e162dab3c0c7e9751ea3957fcee4f4706de51))


## v0.51.1 (2026-11-02)

### Bug Fixes

- **input**: Raise the response window to 6 s
  ([#170](https://github.com/artsworks/f1-pitwall/pull/170),
  [`e6099a7`](https://github.com/artsworks/f1-pitwall/commit/e6099a77d7a41dc4c62aa46ce337aa4dbbc435e7))


## v0.51.0 (2026-11-02)

### Bug Fixes

- **derive**: Red flag keeps safety car status after the restart
  ([#161](https://github.com/artsworks/f1-pitwall/pull/161),
  [`e873790`](https://github.com/artsworks/f1-pitwall/commit/e873790d87a33888754c0a94f071ae06e7a6574e))

- **rules**: Fuel_short needs a larger deficit until burn is measured
  ([#161](https://github.com/artsworks/f1-pitwall/pull/161),
  [`e873790`](https://github.com/artsworks/f1-pitwall/commit/e873790d87a33888754c0a94f071ae06e7a6574e))

- **rules**: Fuel_short starts on lap 3 ([#161](https://github.com/artsworks/f1-pitwall/pull/161),
  [`e873790`](https://github.com/artsworks/f1-pitwall/commit/e873790d87a33888754c0a94f071ae06e7a6574e))

- **rules**: Plan_window_open no longer shares the plan cooldown
  ([#161](https://github.com/artsworks/f1-pitwall/pull/161),
  [`e873790`](https://github.com/artsworks/f1-pitwall/commit/e873790d87a33888754c0a94f071ae06e7a6574e))

- **rules**: Red flag tyre call no longer claims the stops are done
  ([#161](https://github.com/artsworks/f1-pitwall/pull/161),
  [`e873790`](https://github.com/artsworks/f1-pitwall/commit/e873790d87a33888754c0a94f071ae06e7a6574e))

- **strategy**: Call the stop when tyres have under one lap of pace left
  ([#161](https://github.com/artsworks/f1-pitwall/pull/161),
  [`e873790`](https://github.com/artsworks/f1-pitwall/commit/e873790d87a33888754c0a94f071ae06e7a6574e))

- **strategy**: Overcut margin is pace gain minus the gap
  ([#161](https://github.com/artsworks/f1-pitwall/pull/161),
  [`e873790`](https://github.com/artsworks/f1-pitwall/commit/e873790d87a33888754c0a94f071ae06e7a6574e))

### Chores

- **bench**: Add 16 real scenarios and update the baseline
  ([#161](https://github.com/artsworks/f1-pitwall/pull/161),
  [`e873790`](https://github.com/artsworks/f1-pitwall/commit/e873790d87a33888754c0a94f071ae06e7a6574e))

- **bench**: Add spa-wear-double and zandvoort-race-real targets
  ([#161](https://github.com/artsworks/f1-pitwall/pull/161),
  [`e873790`](https://github.com/artsworks/f1-pitwall/commit/e873790d87a33888754c0a94f071ae06e7a6574e))

### Code Style

- **tests**: Ruff format ([#161](https://github.com/artsworks/f1-pitwall/pull/161),
  [`e873790`](https://github.com/artsworks/f1-pitwall/commit/e873790d87a33888754c0a94f071ae06e7a6574e))

### Features

- Red flag tyre change, restart warmup and plan rebuild calls
  ([#161](https://github.com/artsworks/f1-pitwall/pull/161),
  [`e873790`](https://github.com/artsworks/f1-pitwall/commit/e873790d87a33888754c0a94f071ae06e7a6574e))


## v0.50.0 (2026-11-01)

### Bug Fixes

- **rules**: No weather radar call over the dry-to-wet rain calls
  ([#167](https://github.com/artsworks/f1-pitwall/pull/167),
  [`5ddef94`](https://github.com/artsworks/f1-pitwall/commit/5ddef940e928fbb6b80120973a644c127c5abf22))

- **rules**: Weather radar guards yield only to rain calls that can fire
  ([#167](https://github.com/artsworks/f1-pitwall/pull/167),
  [`5ddef94`](https://github.com/artsworks/f1-pitwall/commit/5ddef940e928fbb6b80120973a644c127c5abf22))

- **state**: Drop stale field lap deltas ([#167](https://github.com/artsworks/f1-pitwall/pull/167),
  [`5ddef94`](https://github.com/artsworks/f1-pitwall/commit/5ddef940e928fbb6b80120973a644c127c5abf22))

- **state**: No rain heads-up after the flag
  ([#167](https://github.com/artsworks/f1-pitwall/pull/167),
  [`5ddef94`](https://github.com/artsworks/f1-pitwall/commit/5ddef940e928fbb6b80120973a644c127c5abf22))

### Documentation

- **research**: Record owner weather decisions
  ([#167](https://github.com/artsworks/f1-pitwall/pull/167),
  [`5ddef94`](https://github.com/artsworks/f1-pitwall/commit/5ddef940e928fbb6b80120973a644c127c5abf22))

- **research**: Weather radar and crossover findings; prune field lap deltas
  ([#167](https://github.com/artsworks/f1-pitwall/pull/167),
  [`5ddef94`](https://github.com/artsworks/f1-pitwall/commit/5ddef940e928fbb6b80120973a644c127c5abf22))

### Features

- **rules**: Softer forecast wording when forecast accuracy is approximate
  ([#167](https://github.com/artsworks/f1-pitwall/pull/167),
  [`5ddef94`](https://github.com/artsworks/f1-pitwall/commit/5ddef940e928fbb6b80120973a644c127c5abf22))

- **rules**: Weather radar heads-up, track wetter/drier and crossover projection calls
  ([#167](https://github.com/artsworks/f1-pitwall/pull/167),
  [`5ddef94`](https://github.com/artsworks/f1-pitwall/commit/5ddef940e928fbb6b80120973a644c127c5abf22))


## v0.49.0 (2026-10-31)

### Bug Fixes

- **rules**: Fuel save target counts the lap driven and never reads 0.0
  ([#163](https://github.com/artsworks/f1-pitwall/pull/163),
  [`a165070`](https://github.com/artsworks/f1-pitwall/commit/a16507014f285ffd93fd6546884de4641ba784f7))

### Features

- **rules**: Lift-and-coast and PU thermal management calls
  ([#163](https://github.com/artsworks/f1-pitwall/pull/163),
  [`a165070`](https://github.com/artsworks/f1-pitwall/commit/a16507014f285ffd93fd6546884de4641ba784f7))


## v0.48.0 (2026-10-31)

### Bug Fixes

- **strategy**: Declare rain box urgency ([#169](https://github.com/artsworks/f1-pitwall/pull/169),
  [`09a91e2`](https://github.com/artsworks/f1-pitwall/commit/09a91e24edae2e25508b58a694568140bf7e0e56))

- **strategy**: Name the tyre field and forecast call for
  ([#169](https://github.com/artsworks/f1-pitwall/pull/169),
  [`09a91e2`](https://github.com/artsworks/f1-pitwall/commit/09a91e24edae2e25508b58a694568140bf7e0e56))

### Features

- **strategy**: Add expected-time dry-to-wet calls
  ([#169](https://github.com/artsworks/f1-pitwall/pull/169),
  [`09a91e2`](https://github.com/artsworks/f1-pitwall/commit/09a91e24edae2e25508b58a694568140bf7e0e56))

### Performance Improvements

- **strategy**: Recompute rain stop on session packets only
  ([#169](https://github.com/artsworks/f1-pitwall/pull/169),
  [`09a91e2`](https://github.com/artsworks/f1-pitwall/commit/09a91e24edae2e25508b58a694568140bf7e0e56))


## v0.47.0 (2026-10-31)

### Bug Fixes

- **rules**: Render track-limit warning counts as integers
  ([#160](https://github.com/artsworks/f1-pitwall/pull/160),
  [`fa29c55`](https://github.com/artsworks/f1-pitwall/commit/fa29c5581532d4bb07bdd17b717a35466d725cc3))

- **rules**: Retry track-limit warnings after radio suppression
  ([#160](https://github.com/artsworks/f1-pitwall/pull/160),
  [`fa29c55`](https://github.com/artsworks/f1-pitwall/commit/fa29c5581532d4bb07bdd17b717a35466d725cc3))

### Features

- **rules**: Add track-limit warning escalation
  ([#160](https://github.com/artsworks/f1-pitwall/pull/160),
  [`fa29c55`](https://github.com/artsworks/f1-pitwall/commit/fa29c5581532d4bb07bdd17b717a35466d725cc3))


## v0.46.0 (2026-10-31)

### Bug Fixes

- **rules**: Compare visual compounds for teammate strategy split
  ([#164](https://github.com/artsworks/f1-pitwall/pull/164),
  [`a0bcfa4`](https://github.com/artsworks/f1-pitwall/commit/a0bcfa41eb3bd7c43b586b7c338692d2955bd77e))

### Features

- **rules**: Teammate hold, strategy split and quali tow calls
  ([#164](https://github.com/artsworks/f1-pitwall/pull/164),
  [`a0bcfa4`](https://github.com/artsworks/f1-pitwall/commit/a0bcfa41eb3bd7c43b586b7c338692d2955bd77e))


## v0.45.0 (2026-10-31)

### Bug Fixes

- **rules**: Discard provisional results after classification
  ([#165](https://github.com/artsworks/f1-pitwall/pull/165),
  [`74804d8`](https://github.com/artsworks/f1-pitwall/commit/74804d89de369b2903a67cdf029de83cc6710277))

### Features

- **rules**: Add formation and race-end radio
  ([#165](https://github.com/artsworks/f1-pitwall/pull/165),
  [`74804d8`](https://github.com/artsworks/f1-pitwall/commit/74804d89de369b2903a67cdf029de83cc6710277))


## v0.44.0 (2026-10-31)

### Bug Fixes

- **rules**: Drive-through serve_penalty lines keep the tyre stop separate
  ([#162](https://github.com/artsworks/f1-pitwall/pull/162),
  [`6eaee1f`](https://github.com/artsworks/f1-pitwall/commit/6eaee1feeaa529da8e2dabc8ae01571a20d6299d))

- **state**: Ignore pit-status changes across a flashback for pit_pass_no_stop
  ([#162](https://github.com/artsworks/f1-pitwall/pull/162),
  [`6eaee1f`](https://github.com/artsworks/f1-pitwall/commit/6eaee1feeaa529da8e2dabc8ae01571a20d6299d))

### Features

- **rules**: Drive-through and stop-go reminders, served calls, no tyre call after a drive-through
  ([#162](https://github.com/artsworks/f1-pitwall/pull/162),
  [`6eaee1f`](https://github.com/artsworks/f1-pitwall/commit/6eaee1feeaa529da8e2dabc8ae01571a20d6299d))

- **rules**: No lap count in penalty_pit, drive-through wording for serve_penalty
  ([#162](https://github.com/artsworks/f1-pitwall/pull/162),
  [`6eaee1f`](https://github.com/artsworks/f1-pitwall/commit/6eaee1feeaa529da8e2dabc8ae01571a20d6299d))

### Testing

- **rules**: Match the separate-stop drive-through wording in the replay test
  ([#162](https://github.com/artsworks/f1-pitwall/pull/162),
  [`6eaee1f`](https://github.com/artsworks/f1-pitwall/commit/6eaee1feeaa529da8e2dabc8ae01571a20d6299d))


## v0.43.0 (2026-10-31)

### Bug Fixes

- **rules**: One SC/VSC ending call per restart
  ([#168](https://github.com/artsworks/f1-pitwall/pull/168),
  [`cd9407c`](https://github.com/artsworks/f1-pitwall/commit/cd9407ca2d958e932597204886964a77ea0adf6f))

### Features

- **rules**: SC and VSC restart calls with tyre temps and delta warning
  ([#168](https://github.com/artsworks/f1-pitwall/pull/168),
  [`cd9407c`](https://github.com/artsworks/f1-pitwall/commit/cd9407ca2d958e932597204886964a77ea0adf6f))

### Testing

- **strategy**: Cover cliffed tyres at the late-stop cutoff
  ([#159](https://github.com/artsworks/f1-pitwall/pull/159),
  [`6d384a0`](https://github.com/artsworks/f1-pitwall/commit/6d384a0b92725eff4d6569c6d39ef5e20b54927b))


## v0.42.2 (2026-10-31)

### Bug Fixes

- **bench**: Cap pool workers at 61 on Windows
  ([#158](https://github.com/artsworks/f1-pitwall/pull/158),
  [`8559f69`](https://github.com/artsworks/f1-pitwall/commit/8559f693ad3e1c607f503f2b6e34650b1af1ed5d))

### Performance Improvements

- **bench**: Cache source digests and run scenarios in a process pool
  ([#158](https://github.com/artsworks/f1-pitwall/pull/158),
  [`8559f69`](https://github.com/artsworks/f1-pitwall/commit/8559f693ad3e1c607f503f2b6e34650b1af1ed5d))

- **bench**: Keep scenario-order progress with --jobs 1
  ([#158](https://github.com/artsworks/f1-pitwall/pull/158),
  [`8559f69`](https://github.com/artsworks/f1-pitwall/commit/8559f693ad3e1c607f503f2b6e34650b1af1ed5d))


## v0.42.1 (2026-10-31)

### Bug Fixes

- **menu**: Pit answer follows a late no_stop plan
  ([#156](https://github.com/artsworks/f1-pitwall/pull/156),
  [`6ecbca8`](https://github.com/artsworks/f1-pitwall/commit/6ecbca8b58993fa5363c55c4ede09d96df58cf6f))

- **strategy**: No no_stop while the two-compound stop is owed
  ([#156](https://github.com/artsworks/f1-pitwall/pull/156),
  [`6ecbca8`](https://github.com/artsworks/f1-pitwall/commit/6ecbca8b58993fa5363c55c4ede09d96df58cf6f))

- **strategy**: Stay out when every remaining stop loses time
  ([#156](https://github.com/artsworks/f1-pitwall/pull/156),
  [`6ecbca8`](https://github.com/artsworks/f1-pitwall/commit/6ecbca8b58993fa5363c55c4ede09d96df58cf6f))

### Documentation

- **bench**: Mark brazil-worn-tyres-late-stop as a guard
  ([#156](https://github.com/artsworks/f1-pitwall/pull/156),
  [`6ecbca8`](https://github.com/artsworks/f1-pitwall/commit/6ecbca8b58993fa5363c55c4ede09d96df58cf6f))


## v0.42.0 (2026-10-30)

### Bug Fixes

- **model**: Share thermal fallback lap selection with the engine fuel reference
  ([#153](https://github.com/artsworks/f1-pitwall/pull/153),
  [`33594f4`](https://github.com/artsworks/f1-pitwall/commit/33594f45316063f6e7cfac5287cccf8cae60783a))

### Features

- **bench**: Inject_rival_pit mutation with overcut and undercut target scenarios
  ([#153](https://github.com/artsworks/f1-pitwall/pull/153),
  [`33594f4`](https://github.com/artsworks/f1-pitwall/commit/33594f45316063f6e7cfac5287cccf8cae60783a))

### Testing

- **bench**: Overcut and undercut scenarios with inject_rival_pit mutation, thermal fallback in
  fit_stint ([#153](https://github.com/artsworks/f1-pitwall/pull/153),
  [`33594f4`](https://github.com/artsworks/f1-pitwall/commit/33594f45316063f6e7cfac5287cccf8cae60783a))


## v0.41.1 (2026-10-30)

### Bug Fixes

- **bench**: Clear damage mutation wing at the next pit stop
  ([#154](https://github.com/artsworks/f1-pitwall/pull/154),
  [`56ac474`](https://github.com/artsworks/f1-pitwall/commit/56ac47451371308ae8637f7cab35d481a32255a5))


## v0.41.0 (2026-10-30)

### Bug Fixes

- **cli**: Keep derive command removed ([#152](https://github.com/artsworks/f1-pitwall/pull/152),
  [`a171b13`](https://github.com/artsworks/f1-pitwall/commit/a171b137741449cdcb786d46dff99270e79f7614))

- **strategy**: Gate stacked stops and in-lap evidence
  ([#152](https://github.com/artsworks/f1-pitwall/pull/152),
  [`a171b13`](https://github.com/artsworks/f1-pitwall/commit/a171b137741449cdcb786d46dff99270e79f7614))

### Features

- **strategy**: Detect double stacks and add stacking pit loss
  ([#152](https://github.com/artsworks/f1-pitwall/pull/152),
  [`a171b13`](https://github.com/artsworks/f1-pitwall/commit/a171b137741449cdcb786d46dff99270e79f7614))

### Testing

- **engine**: Include stack flag in cache key assertion
  ([#152](https://github.com/artsworks/f1-pitwall/pull/152),
  [`a171b13`](https://github.com/artsworks/f1-pitwall/commit/a171b137741449cdcb786d46dff99270e79f7614))


## v0.40.0 (2026-10-30)

### Bug Fixes

- **strategy**: Preserve Monte Carlo cache plan suffix
  ([#151](https://github.com/artsworks/f1-pitwall/pull/151),
  [`bf6ca65`](https://github.com/artsworks/f1-pitwall/commit/bf6ca65dfee99901d93a0a4a42efeef87163dd86))

- **strategy**: Refresh damage timing and reject transient pace deficits
  ([#151](https://github.com/artsworks/f1-pitwall/pull/151),
  [`bf6ca65`](https://github.com/artsworks/f1-pitwall/commit/bf6ca65dfee99901d93a0a4a42efeef87163dd86))

### Features

- **strategy**: Rebuild plans on lap-1 damage or position loss
  ([#151](https://github.com/artsworks/f1-pitwall/pull/151),
  [`bf6ca65`](https://github.com/artsworks/f1-pitwall/commit/bf6ca65dfee99901d93a0a4a42efeef87163dd86))


## v0.39.2 (2026-10-30)

### Bug Fixes

- **web**: Stop track-limits chip overwriting track_info, which blanked the weather tile
  ([#150](https://github.com/artsworks/f1-pitwall/pull/150),
  [`395c7af`](https://github.com/artsworks/f1-pitwall/commit/395c7afb4cd0fb273adc1bc4cd1ef07b1b290639))

### Chores

- **deps**: Bump astral-sh/setup-uv ([#147](https://github.com/artsworks/f1-pitwall/pull/147),
  [`92b90f9`](https://github.com/artsworks/f1-pitwall/commit/92b90f939c4d458f7a0554381622d43348958aef))


## v0.39.1 (2026-10-30)

### Bug Fixes

- **strategy**: Call the SC cheap stop when the plan still owes a stop
  ([#148](https://github.com/artsworks/f1-pitwall/pull/148),
  [`51ec827`](https://github.com/artsworks/f1-pitwall/commit/51ec827f18520f09020391a933d53e5374d357ca))


## v0.39.0 (2026-10-30)

### Bug Fixes

- **model**: Align forecast fuel reference with the fitted laps
  ([#145](https://github.com/artsworks/f1-pitwall/pull/145),
  [`08b8439`](https://github.com/artsworks/f1-pitwall/commit/08b8439c2d58a467c3bc1ceff3f7af4e799360f7))

- **model**: Fit the stint in memory when persistence is off
  ([#145](https://github.com/artsworks/f1-pitwall/pull/145),
  [`08b8439`](https://github.com/artsworks/f1-pitwall/commit/08b8439c2d58a467c3bc1ceff3f7af4e799360f7))

- **radio**: Gate slow pace_check on the completed lap's traffic
  ([#145](https://github.com/artsworks/f1-pitwall/pull/145),
  [`08b8439`](https://github.com/artsworks/f1-pitwall/commit/08b8439c2d58a467c3bc1ceff3f7af4e799360f7))

- **radio**: Grade pace against the forecast for the lap being driven
  ([#145](https://github.com/artsworks/f1-pitwall/pull/145),
  [`08b8439`](https://github.com/artsworks/f1-pitwall/commit/08b8439c2d58a467c3bc1ceff3f7af4e799360f7))

- **radio**: Hold pace_check until the deg fit settles
  ([#145](https://github.com/artsworks/f1-pitwall/pull/145),
  [`08b8439`](https://github.com/artsworks/f1-pitwall/commit/08b8439c2d58a467c3bc1ceff3f7af4e799360f7))

### Chores

- **tracks**: Promote learned overlays from learning pack
  ([#146](https://github.com/artsworks/f1-pitwall/pull/146),
  [`36bca36`](https://github.com/artsworks/f1-pitwall/commit/36bca362d8fc1b80cf286983e5561e6c91e6da36))

### Documentation

- Move the no-persistence fit note below the fold list
  ([#145](https://github.com/artsworks/f1-pitwall/pull/145),
  [`08b8439`](https://github.com/artsworks/f1-pitwall/commit/08b8439c2d58a467c3bc1ceff3f7af4e799360f7))

- Split pace_check sentence ([#145](https://github.com/artsworks/f1-pitwall/pull/145),
  [`08b8439`](https://github.com/artsworks/f1-pitwall/commit/08b8439c2d58a467c3bc1ceff3f7af4e799360f7))

### Features

- **radio**: Pace check call and catch laps on battle_catching
  ([#145](https://github.com/artsworks/f1-pitwall/pull/145),
  [`08b8439`](https://github.com/artsworks/f1-pitwall/commit/08b8439c2d58a467c3bc1ceff3f7af4e799360f7))


## v0.38.1 (2026-10-27)

### Bug Fixes

- **strategy**: Skip wrong-tyre warning after a drive-through
  ([#144](https://github.com/artsworks/f1-pitwall/pull/144),
  [`228271b`](https://github.com/artsworks/f1-pitwall/commit/228271bb477fea45afa2fc14ea8f101abff40038))


## v0.38.0 (2026-10-27)

### Bug Fixes

- **strategy**: Ignore flashback pit state in wrong-tyre latch
  ([#143](https://github.com/artsworks/f1-pitwall/pull/143),
  [`da8a0a9`](https://github.com/artsworks/f1-pitwall/commit/da8a0a9339c81d04b909ae6aa548477eba7a7784))

- **strategy**: Latch expected tyre at pit entry so wrong-tyre warning works under SC/VSC
  ([#143](https://github.com/artsworks/f1-pitwall/pull/143),
  [`da8a0a9`](https://github.com/artsworks/f1-pitwall/commit/da8a0a9339c81d04b909ae6aa548477eba7a7784))

### Documentation

- Drop v1 pit-exit and final-lap gallery shots
  ([#142](https://github.com/artsworks/f1-pitwall/pull/142),
  [`9b14be1`](https://github.com/artsworks/f1-pitwall/commit/9b14be1c7e0a646f5c7016ad0f1e5485f85fe6ab))

- Update guide, design notes and gallery for dashboard v2
  ([#142](https://github.com/artsworks/f1-pitwall/pull/142),
  [`9b14be1`](https://github.com/artsworks/f1-pitwall/commit/9b14be1c7e0a646f5c7016ad0f1e5485f85fe6ab))

### Features

- **dashboard**: Compound chips on execution card and rival rows, wrong-tyre warning
  ([#143](https://github.com/artsworks/f1-pitwall/pull/143),
  [`da8a0a9`](https://github.com/artsworks/f1-pitwall/commit/da8a0a9339c81d04b909ae6aa548477eba7a7784))


## v0.37.0 (2026-10-27)

### Bug Fixes

- **cert**: Don't crash on YAML aliases when keeping line comments
  ([#139](https://github.com/artsworks/f1-pitwall/pull/139),
  [`91c439b`](https://github.com/artsworks/f1-pitwall/commit/91c439b1fdcbafa1b2092f83ca8461b6536cd3e8))

- **cert**: Fail when HTTPS is not enabled; installers read the effective scheme
  ([#139](https://github.com/artsworks/f1-pitwall/pull/139),
  [`91c439b`](https://github.com/artsworks/f1-pitwall/commit/91c439b1fdcbafa1b2092f83ca8461b6536cd3e8))

- **cert**: Keep trailing comments on rewritten https lines
  ([#139](https://github.com/artsworks/f1-pitwall/pull/139),
  [`91c439b`](https://github.com/artsworks/f1-pitwall/commit/91c439b1fdcbafa1b2092f83ca8461b6536cd3e8))

- **cert**: Restrict ~/.pitwall and private key permissions
  ([#139](https://github.com/artsworks/f1-pitwall/pull/139),
  [`91c439b`](https://github.com/artsworks/f1-pitwall/commit/91c439b1fdcbafa1b2092f83ca8461b6536cd3e8))

- **cert**: Restrict ~/.pitwall before mkcert writes the key
  ([#139](https://github.com/artsworks/f1-pitwall/pull/139),
  [`91c439b`](https://github.com/artsworks/f1-pitwall/commit/91c439b1fdcbafa1b2092f83ca8461b6536cd3e8))

- **cli**: Anchor certs, bench scenarios and voice spike log to the install dir
  ([#139](https://github.com/artsworks/f1-pitwall/pull/139),
  [`91c439b`](https://github.com/artsworks/f1-pitwall/commit/91c439b1fdcbafa1b2092f83ca8461b6536cd3e8))

- **install**: Keep caller cwd and put the real bin dir on PATH
  ([#139](https://github.com/artsworks/f1-pitwall/pull/139),
  [`91c439b`](https://github.com/artsworks/f1-pitwall/commit/91c439b1fdcbafa1b2092f83ca8461b6536cd3e8))

### Code Style

- **cert**: Format certificate changes ([#139](https://github.com/artsworks/f1-pitwall/pull/139),
  [`91c439b`](https://github.com/artsworks/f1-pitwall/commit/91c439b1fdcbafa1b2092f83ca8461b6536cd3e8))

### Documentation

- **cert**: Tell users to keep the key private and that https line comments are not kept
  ([#139](https://github.com/artsworks/f1-pitwall/pull/139),
  [`91c439b`](https://github.com/artsworks/f1-pitwall/commit/91c439b1fdcbafa1b2092f83ca8461b6536cd3e8))

### Features

- **cli**: Pitwall cert sets up HTTPS for phone radio
  ([#139](https://github.com/artsworks/f1-pitwall/pull/139),
  [`91c439b`](https://github.com/artsworks/f1-pitwall/commit/91c439b1fdcbafa1b2092f83ca8461b6536cd3e8))

- **install**: Global pitwall command on PATH
  ([#139](https://github.com/artsworks/f1-pitwall/pull/139),
  [`91c439b`](https://github.com/artsworks/f1-pitwall/commit/91c439b1fdcbafa1b2092f83ca8461b6536cd3e8))


## v0.36.0 (2026-10-27)

### Bug Fixes

- **web**: Render driver menu reply card from menu_answer call tags
  ([#140](https://github.com/artsworks/f1-pitwall/pull/140),
  [`320d603`](https://github.com/artsworks/f1-pitwall/commit/320d60361afc01fdb773b372ae1ef9b0ca06419a))

- **web**: Stack race pit board cards on separate rows
  ([#140](https://github.com/artsworks/f1-pitwall/pull/140),
  [`320d603`](https://github.com/artsworks/f1-pitwall/commit/320d60361afc01fdb773b372ae1ef9b0ca06419a))

### Chores

- **server**: Bound forced-exit lifespan shutdown
  ([#138](https://github.com/artsworks/f1-pitwall/pull/138),
  [`b8f4a69`](https://github.com/artsworks/f1-pitwall/commit/b8f4a69e5f13aefd9c51e474e1a828e5a536ea74))

- **server**: Print shutdown notice, skip untracked TLS wait
  ([#138](https://github.com/artsworks/f1-pitwall/pull/138),
  [`b8f4a69`](https://github.com/artsworks/f1-pitwall/commit/b8f4a69e5f13aefd9c51e474e1a828e5a536ea74))

### Continuous Integration

- Deploy Pages from a workflow that runs only on docs changes
  ([#137](https://github.com/artsworks/f1-pitwall/pull/137),
  [`4dd0e64`](https://github.com/artsworks/f1-pitwall/commit/4dd0e64bac25e6db435896568d163bfefc2e151f))

### Features

- **web**: Uplift dashboard to v2 layout, motion and infographic status
  ([#140](https://github.com/artsworks/f1-pitwall/pull/140),
  [`320d603`](https://github.com/artsworks/f1-pitwall/commit/320d60361afc01fdb773b372ae1ef9b0ca06419a))

### Refactoring

- Group learning and ops modules into packages
  ([#132](https://github.com/artsworks/f1-pitwall/pull/132),
  [`bb36ccc`](https://github.com/artsworks/f1-pitwall/commit/bb36ccc0a8b69379cff27690af8f00a42662da38))

- Share threshold, number and UID helpers ([#133](https://github.com/artsworks/f1-pitwall/pull/133),
  [`0d96ba8`](https://github.com/artsworks/f1-pitwall/commit/0d96ba81fd282754d95a271bf121f5e226196f21))


## v0.35.3 (2026-10-25)

### Performance Improvements

- **config**: Parse config YAML with the libyaml C loader
  ([#134](https://github.com/artsworks/f1-pitwall/pull/134),
  [`e1cd66b`](https://github.com/artsworks/f1-pitwall/commit/e1cd66befc6ad4b12429ec9aa453007f8962da54))

### Testing

- **config**: Pin YAML loader to safe loaders, assert libyaml in CI
  ([#134](https://github.com/artsworks/f1-pitwall/pull/134),
  [`e1cd66b`](https://github.com/artsworks/f1-pitwall/commit/e1cd66befc6ad4b12429ec9aa453007f8962da54))


## v0.35.2 (2026-10-25)

### Bug Fixes

- **store**: One lap row per (session, car, lap); persist player sector times
  ([#136](https://github.com/artsworks/f1-pitwall/pull/136),
  [`ecf822c`](https://github.com/artsworks/f1-pitwall/commit/ecf822c08d2988ac0757bfa291c339ab8b78296d))

- **store**: Schema reconcile keeps the newest row when rebuilding laps_key
  ([#136](https://github.com/artsworks/f1-pitwall/pull/136),
  [`ecf822c`](https://github.com/artsworks/f1-pitwall/commit/ecf822c08d2988ac0757bfa291c339ab8b78296d))


## v0.35.1 (2026-10-25)

### Bug Fixes

- **config**: Watch missing profile and rules dir so poll sees them return
  ([#135](https://github.com/artsworks/f1-pitwall/pull/135),
  [`b1f285e`](https://github.com/artsworks/f1-pitwall/commit/b1f285ebaf9ea563dd4517734e014917ce4a6df5))

### Performance Improvements

- **config**: Stop rescanning config folders on every poll
  ([#135](https://github.com/artsworks/f1-pitwall/pull/135),
  [`b1f285e`](https://github.com/artsworks/f1-pitwall/commit/b1f285ebaf9ea563dd4517734e014917ce4a6df5))

### Refactoring

- Remove dead code ([#131](https://github.com/artsworks/f1-pitwall/pull/131),
  [`224b409`](https://github.com/artsworks/f1-pitwall/commit/224b40986ff87f22803a75724f64df0724ba6b13))


## v0.35.0 (2026-10-24)

### Bug Fixes

- **web**: Over-scale tag reads ⚠ >120° instead of repeating the temperature
  ([#130](https://github.com/artsworks/f1-pitwall/pull/130),
  [`d0885c0`](https://github.com/artsworks/f1-pitwall/commit/d0885c035207de1b8f0bc1a4a0b12c903d5ef307))

### Documentation

- Describe current state; move M0–M4 plan and early planning docs to history
  ([#129](https://github.com/artsworks/f1-pitwall/pull/129),
  [`10df66b`](https://github.com/artsworks/f1-pitwall/commit/10df66b1762fec07db3297be6143a808e7a9f052))

- Drop SAPI as a speech engine, add command examples to README
  ([#128](https://github.com/artsworks/f1-pitwall/pull/128),
  [`69c9089`](https://github.com/artsworks/f1-pitwall/commit/69c90897ee1c3aecf51d1c7025fa64847d5217c4))

### Features

- **web**: Tyre meter on 40–120 °C scale with compound band and over-scale tag
  ([#130](https://github.com/artsworks/f1-pitwall/pull/130),
  [`d0885c0`](https://github.com/artsworks/f1-pitwall/commit/d0885c035207de1b8f0bc1a4a0b12c903d5ef307))


## v0.34.0 (2026-10-24)

### Bug Fixes

- Cover review findings 1, 4, 5, 6 (docs, tests, sector loss text)
  ([#124](https://github.com/artsworks/f1-pitwall/pull/124),
  [`6ee92aa`](https://github.com/artsworks/f1-pitwall/commit/6ee92aa05bc86d653c1e678c91fe2afd39e28f5a))

- Rebuild plans A/B on mindset change; zero sector gate keeps mistake calls
  ([#124](https://github.com/artsworks/f1-pitwall/pull/124),
  [`6ee92aa`](https://github.com/artsworks/f1-pitwall/commit/6ee92aa05bc86d653c1e678c91fe2afd39e28f5a))

- **battle**: Scale chase_prob by driver confidence
  ([#124](https://github.com/artsworks/f1-pitwall/pull/124),
  [`6ee92aa`](https://github.com/artsworks/f1-pitwall/commit/6ee92aa05bc86d653c1e678c91fe2afd39e28f5a))

- **rules**: Drop battle contradicts that broke radio grades; update MC cache key test
  ([#124](https://github.com/artsworks/f1-pitwall/pull/124),
  [`6ee92aa`](https://github.com/artsworks/f1-pitwall/commit/6ee92aa05bc86d653c1e678c91fe2afd39e28f5a))

### Code Style

- Ruff format test_cli_start ([#124](https://github.com/artsworks/f1-pitwall/pull/124),
  [`6ee92aa`](https://github.com/artsworks/f1-pitwall/commit/6ee92aa05bc86d653c1e678c91fe2afd39e28f5a))

### Features

- **cli**: Hyperlink debrief path; share the folder-link helper
  ([#124](https://github.com/artsworks/f1-pitwall/pull/124),
  [`6ee92aa`](https://github.com/artsworks/f1-pitwall/commit/6ee92aa05bc86d653c1e678c91fe2afd39e28f5a))

- **cli**: Hyperlink learning pack path to its folder
  ([#124](https://github.com/artsworks/f1-pitwall/pull/124),
  [`6ee92aa`](https://github.com/artsworks/f1-pitwall/commit/6ee92aa05bc86d653c1e678c91fe2afd39e28f5a))

- **mindset**: Wire aggressive mindset through planning and rules
  ([#124](https://github.com/artsworks/f1-pitwall/pull/124),
  [`6ee92aa`](https://github.com/artsworks/f1-pitwall/commit/6ee92aa05bc86d653c1e678c91fe2afd39e28f5a))

### Refactoring

- Drop no-op clamp on MC stop offsets ([#124](https://github.com/artsworks/f1-pitwall/pull/124),
  [`6ee92aa`](https://github.com/artsworks/f1-pitwall/commit/6ee92aa05bc86d653c1e678c91fe2afd39e28f5a))


## v0.33.0 (2026-10-23)

### Bug Fixes

- **install**: Mac git check, prompt layout, LAN IP order
  ([#127](https://github.com/artsworks/f1-pitwall/pull/127),
  [`1d8e695`](https://github.com/artsworks/f1-pitwall/commit/1d8e6957be7d083d6405240420d6f79214c5971d))

- **install**: Pick Piper when its voice exists, check project name, Windows-safe update docs
  ([#127](https://github.com/artsworks/f1-pitwall/pull/127),
  [`1d8e695`](https://github.com/artsworks/f1-pitwall/commit/1d8e6957be7d083d6405240420d6f79214c5971d))

- **install**: VC++ runtime check, option-2 audio line, flush update output
  ([#127](https://github.com/artsworks/f1-pitwall/pull/127),
  [`1d8e695`](https://github.com/artsworks/f1-pitwall/commit/1d8e6957be7d083d6405240420d6f79214c5971d))

### Continuous Integration

- **release**: Create a GitHub Release for each version tag
  ([#127](https://github.com/artsworks/f1-pitwall/pull/127),
  [`1d8e695`](https://github.com/artsworks/f1-pitwall/commit/1d8e6957be7d083d6405240420d6f79214c5971d))

### Documentation

- Add step-by-step install guide ([#127](https://github.com/artsworks/f1-pitwall/pull/127),
  [`1d8e695`](https://github.com/artsworks/f1-pitwall/commit/1d8e6957be7d083d6405240420d6f79214c5971d))

### Features

- **install**: Add installers and self-update command
  ([#127](https://github.com/artsworks/f1-pitwall/pull/127),
  [`1d8e695`](https://github.com/artsworks/f1-pitwall/commit/1d8e6957be7d083d6405240420d6f79214c5971d))

- **install**: One-line installers, pitwall update and install guide
  ([#127](https://github.com/artsworks/f1-pitwall/pull/127),
  [`1d8e695`](https://github.com/artsworks/f1-pitwall/commit/1d8e6957be7d083d6405240420d6f79214c5971d))


## v0.32.0 (2026-10-23)

### Bug Fixes

- Tyre window colours, F1 26 track refit, rival tyres and warning counts
  ([#126](https://github.com/artsworks/f1-pitwall/pull/126),
  [`e1897c1`](https://github.com/artsworks/f1-pitwall/commit/e1897c1f116ec2d58cc7fc2342d3b856bb69f2c1))

- **dashboard**: Map rival compound labels
  ([#126](https://github.com/artsworks/f1-pitwall/pull/126),
  [`e1897c1`](https://github.com/artsworks/f1-pitwall/commit/e1897c1f116ec2d58cc7fc2342d3b856bb69f2c1))

- **engine**: Widen tyre windows and filter pit-loss outliers
  ([#126](https://github.com/artsworks/f1-pitwall/pull/126),
  [`e1897c1`](https://github.com/artsworks/f1-pitwall/commit/e1897c1f116ec2d58cc7fc2342d3b856bb69f2c1))

- **rules**: Count off-track passes as corner cuts
  ([#126](https://github.com/artsworks/f1-pitwall/pull/126),
  [`e1897c1`](https://github.com/artsworks/f1-pitwall/commit/e1897c1f116ec2d58cc7fc2342d3b856bb69f2c1))

- **state**: Count all corner-cut warnings together
  ([#126](https://github.com/artsworks/f1-pitwall/pull/126),
  [`e1897c1`](https://github.com/artsworks/f1-pitwall/commit/e1897c1f116ec2d58cc7fc2342d3b856bb69f2c1))

- **state**: Count WIDE warnings from Lap Data
  ([#126](https://github.com/artsworks/f1-pitwall/pull/126),
  [`e1897c1`](https://github.com/artsworks/f1-pitwall/commit/e1897c1f116ec2d58cc7fc2342d3b856bb69f2c1))

- **state**: Hide rival tyre age until history shows the new stint
  ([#126](https://github.com/artsworks/f1-pitwall/pull/126),
  [`e1897c1`](https://github.com/artsworks/f1-pitwall/commit/e1897c1f116ec2d58cc7fc2342d3b856bb69f2c1))

- **state**: One limits kind for track-limit warnings
  ([#126](https://github.com/artsworks/f1-pitwall/pull/126),
  [`e1897c1`](https://github.com/artsworks/f1-pitwall/commit/e1897c1f116ec2d58cc7fc2342d3b856bb69f2c1))

### Code Style

- **state**: Format rival age guard ([#126](https://github.com/artsworks/f1-pitwall/pull/126),
  [`e1897c1`](https://github.com/artsworks/f1-pitwall/commit/e1897c1f116ec2d58cc7fc2342d3b856bb69f2c1))

### Documentation

- Add Melbourne v0.29.0 demo video beside the weekend demo
  ([#125](https://github.com/artsworks/f1-pitwall/pull/125),
  [`9cef0c4`](https://github.com/artsworks/f1-pitwall/commit/9cef0c49525ae59e320f3841fbba5037ef15a798))

- Corner-cut rule fires on PENA 7 ([#126](https://github.com/artsworks/f1-pitwall/pull/126),
  [`e1897c1`](https://github.com/artsworks/f1-pitwall/commit/e1897c1f116ec2d58cc7fc2342d3b856bb69f2c1))

- **mockup**: Sync reimagined dashboard with the live build
  ([#126](https://github.com/artsworks/f1-pitwall/pull/126),
  [`e1897c1`](https://github.com/artsworks/f1-pitwall/commit/e1897c1f116ec2d58cc7fc2342d3b856bb69f2c1))

- **mockup**: Warning display options ([#126](https://github.com/artsworks/f1-pitwall/pull/126),
  [`e1897c1`](https://github.com/artsworks/f1-pitwall/commit/e1897c1f116ec2d58cc7fc2342d3b856bb69f2c1))

### Features

- **dashboard**: Show rival tyres and infringement warnings
  ([#126](https://github.com/artsworks/f1-pitwall/pull/126),
  [`e1897c1`](https://github.com/artsworks/f1-pitwall/commit/e1897c1f116ec2d58cc7fc2342d3b856bb69f2c1))

- **dashboard**: Split warning chip into cuts and track limits
  ([#126](https://github.com/artsworks/f1-pitwall/pull/126),
  [`e1897c1`](https://github.com/artsworks/f1-pitwall/commit/e1897c1f116ec2d58cc7fc2342d3b856bb69f2c1))

- **tracks**: Sync F1 26 learning overlays
  ([#126](https://github.com/artsworks/f1-pitwall/pull/126),
  [`e1897c1`](https://github.com/artsworks/f1-pitwall/commit/e1897c1f116ec2d58cc7fc2342d3b856bb69f2c1))


## v0.31.1 (2026-10-20)

### Bug Fixes

- **quali**: Stop false "through" calls; sync Melbourne overlay
  ([#123](https://github.com/artsworks/f1-pitwall/pull/123),
  [`0a12b2b`](https://github.com/artsworks/f1-pitwall/commit/0a12b2b6076164eca35b2b4fc5499b6a64eaa86e))


## v0.31.0 (2026-10-19)

### Bug Fixes

- **driver**: Filter pit-lane passes and unknown SC laps
  ([#120](https://github.com/artsworks/f1-pitwall/pull/120),
  [`cd9e063`](https://github.com/artsworks/f1-pitwall/commit/cd9e0637114a7497ae3e9f50ffb78ae09225cb50))

- **driver**: Preserve folds and backfill stored sessions
  ([#120](https://github.com/artsworks/f1-pitwall/pull/120),
  [`cd9e063`](https://github.com/artsworks/f1-pitwall/commit/cd9e0637114a7497ae3e9f50ffb78ae09225cb50))

### Code Style

- **web**: Dim driver rating source in DRV chip
  ([#120](https://github.com/artsworks/f1-pitwall/pull/120),
  [`cd9e063`](https://github.com/artsworks/f1-pitwall/commit/cd9e0637114a7497ae3e9f50ffb78ae09225cb50))

### Features

- **driver**: Overtake and infringement components
  ([#120](https://github.com/artsworks/f1-pitwall/pull/120),
  [`cd9e063`](https://github.com/artsworks/f1-pitwall/commit/cd9e0637114a7497ae3e9f50ffb78ae09225cb50))

- **strategy**: Per-track driver rating scales pit advice
  ([#120](https://github.com/artsworks/f1-pitwall/pull/120),
  [`cd9e063`](https://github.com/artsworks/f1-pitwall/commit/cd9e0637114a7497ae3e9f50ffb78ae09225cb50))

- **web,cli**: Show learned driver rating on dashboard and terminal
  ([#120](https://github.com/artsworks/f1-pitwall/pull/120),
  [`cd9e063`](https://github.com/artsworks/f1-pitwall/commit/cd9e0637114a7497ae3e9f50ffb78ae09225cb50))


## v0.30.0 (2026-10-19)

### Features

- **cli**: Print progress to stderr for recording commands
  ([#122](https://github.com/artsworks/f1-pitwall/pull/122),
  [`cbfeb20`](https://github.com/artsworks/f1-pitwall/commit/cbfeb2026442fe299222e116d8db5916147bf23c))


## v0.29.0 (2026-10-18)

### Bug Fixes

- **rules**: Keep pit-exit and energy-over variants accurate
  ([#119](https://github.com/artsworks/f1-pitwall/pull/119),
  [`d7b5187`](https://github.com/artsworks/f1-pitwall/commit/d7b518769e8a2b6c9df0d4bf16f9a15d5a8c2eb7))

### Continuous Integration

- Add job timeouts, run fast tests on main, add manual full-suite job
  ([#118](https://github.com/artsworks/f1-pitwall/pull/118),
  [`cfa33e7`](https://github.com/artsworks/f1-pitwall/commit/cfa33e7a29dba59b3d05c9d507ec326fa96385a0))

### Features

- **rules**: Double radio phrasing variants
  ([#119](https://github.com/artsworks/f1-pitwall/pull/119),
  [`d7b5187`](https://github.com/artsworks/f1-pitwall/commit/d7b518769e8a2b6c9df0d4bf16f9a15d5a8c2eb7))


## v0.28.0 (2026-10-18)

### Bug Fixes

- **battle**: Treat unknown rival tyre age as unknown, not fresh
  ([#115](https://github.com/artsworks/f1-pitwall/pull/115),
  [`262d0f6`](https://github.com/artsworks/f1-pitwall/commit/262d0f616a8a0756b7b547e720a25c9da804ede1))

- **rules**: Guard battle_let_by on rival change without a generic bind
  ([#115](https://github.com/artsworks/f1-pitwall/pull/115),
  [`262d0f6`](https://github.com/artsworks/f1-pitwall/commit/262d0f616a8a0756b7b547e720a25c9da804ede1))

- **rules**: Re-arm and revalidate battle_let_by, bind it to the rival
  ([#115](https://github.com/artsworks/f1-pitwall/pull/115),
  [`262d0f6`](https://github.com/artsworks/f1-pitwall/commit/262d0f616a8a0756b7b547e720a25c9da804ede1))

### Features

- **rules**: Add battle_let_by call when defending is hopeless
  ([#115](https://github.com/artsworks/f1-pitwall/pull/115),
  [`262d0f6`](https://github.com/artsworks/f1-pitwall/commit/262d0f616a8a0756b7b547e720a25c9da804ede1))

### Testing

- **dispatcher**: Mark battle tyre data as known
  ([#115](https://github.com/artsworks/f1-pitwall/pull/115),
  [`262d0f6`](https://github.com/artsworks/f1-pitwall/commit/262d0f616a8a0756b7b547e720a25c9da804ede1))


## v0.27.0 (2026-10-18)

### Bug Fixes

- **config**: Reject zero pressure_size_large_c and medium above large
  ([#112](https://github.com/artsworks/f1-pitwall/pull/112),
  [`535de7d`](https://github.com/artsworks/f1-pitwall/commit/535de7dab75165aa9e289cca35cd60e944ab9066))

- **config**: Roll back a live override the reload rejects
  ([#112](https://github.com/artsworks/f1-pitwall/pull/112),
  [`535de7d`](https://github.com/artsworks/f1-pitwall/commit/535de7dab75165aa9e289cca35cd60e944ab9066))

- **engine**: Count run fuel from the end of the out lap
  ([#112](https://github.com/artsworks/f1-pitwall/pull/112),
  [`535de7d`](https://github.com/artsworks/f1-pitwall/commit/535de7dab75165aa9e289cca35cd60e944ab9066))

- **engine**: Drop run fuel deltas a flashback erased
  ([#112](https://github.com/artsworks/f1-pitwall/pull/112),
  [`535de7d`](https://github.com/artsworks/f1-pitwall/commit/535de7dab75165aa9e289cca35cd60e944ab9066))

- **engine**: Drop session fuel deltas a flashback erased
  ([#112](https://github.com/artsworks/f1-pitwall/pull/112),
  [`535de7d`](https://github.com/artsworks/f1-pitwall/commit/535de7dab75165aa9e289cca35cd60e944ab9066))

- **setup**: Ignore experiment-tier recs for the stop wing call
  ([#112](https://github.com/artsworks/f1-pitwall/pull/112),
  [`535de7d`](https://github.com/artsworks/f1-pitwall/commit/535de7dab75165aa9e289cca35cd60e944ab9066))

- **state**: Cap the tyre window inset on narrow windows
  ([#112](https://github.com/artsworks/f1-pitwall/pull/112),
  [`535de7d`](https://github.com/artsworks/f1-pitwall/commit/535de7dab75165aa9e289cca35cd60e944ab9066))

- **state**: Fill sector benchmarks in races
  ([#112](https://github.com/artsworks/f1-pitwall/pull/112),
  [`535de7d`](https://github.com/artsworks/f1-pitwall/commit/535de7dab75165aa9e289cca35cd60e944ab9066))

- **web**: Wrap setup legend so TRY note is not clipped
  ([#112](https://github.com/artsworks/f1-pitwall/pull/112),
  [`535de7d`](https://github.com/artsworks/f1-pitwall/commit/535de7dab75165aa9e289cca35cd60e944ab9066))

### Features

- Retune setup and pressure advice ([#112](https://github.com/artsworks/f1-pitwall/pull/112),
  [`535de7d`](https://github.com/artsworks/f1-pitwall/commit/535de7dab75165aa9e289cca35cd60e944ab9066))

- Retune setup and pressure advice, redesign the garage screen
  ([#112](https://github.com/artsworks/f1-pitwall/pull/112),
  [`535de7d`](https://github.com/artsworks/f1-pitwall/commit/535de7dab75165aa9e289cca35cd60e944ab9066))

- **web**: Name sector benchmarks on the pit board
  ([#112](https://github.com/artsworks/f1-pitwall/pull/112),
  [`535de7d`](https://github.com/artsworks/f1-pitwall/commit/535de7dab75165aa9e289cca35cd60e944ab9066))

- **web**: Redesign garage screen with run fuel, tyre temps and sector gaps
  ([#112](https://github.com/artsworks/f1-pitwall/pull/112),
  [`535de7d`](https://github.com/artsworks/f1-pitwall/commit/535de7dab75165aa9e289cca35cd60e944ab9066))

- **web**: Show the pit board in races while in the pit lane
  ([#112](https://github.com/artsworks/f1-pitwall/pull/112),
  [`535de7d`](https://github.com/artsworks/f1-pitwall/commit/535de7dab75165aa9e289cca35cd60e944ab9066))


## v0.26.0 (2026-10-18)

### Continuous Integration

- Split PR tests into fast and replay shards
  ([#109](https://github.com/artsworks/f1-pitwall/pull/109),
  [`19ff630`](https://github.com/artsworks/f1-pitwall/commit/19ff6305e4e1624ccc7b060969b04b614e5bb9aa))

### Documentation

- Add search and social metadata to the landing page
  ([#110](https://github.com/artsworks/f1-pitwall/pull/110),
  [`bc236d9`](https://github.com/artsworks/f1-pitwall/commit/bc236d9769e3122acde952019e153af916741aa4))

- Embed the demo video on the landing page
  ([#111](https://github.com/artsworks/f1-pitwall/pull/111),
  [`be434b5`](https://github.com/artsworks/f1-pitwall/commit/be434b544f227dccd6f3b96d616839e7bc0e2797))

- Use the owner's favicon set and add a web manifest
  ([#110](https://github.com/artsworks/f1-pitwall/pull/110),
  [`bc236d9`](https://github.com/artsworks/f1-pitwall/commit/bc236d9769e3122acde952019e153af916741aa4))

### Features

- **radio**: Budget steps silence, 15 and unlimited
  ([#114](https://github.com/artsworks/f1-pitwall/pull/114),
  [`9304ddf`](https://github.com/artsworks/f1-pitwall/commit/9304ddf1ab86d4e723bdf94fff22142873a198c9))


## v0.25.0 (2026-10-16)

### Features

- **strategy**: Model degradation and plan uncertainty
  ([#108](https://github.com/artsworks/f1-pitwall/pull/108),
  [`5ab3724`](https://github.com/artsworks/f1-pitwall/commit/5ab37249705de64b64b68b8345a0e90b772ae7fc))


## v0.24.0 (2026-10-16)

### Bug Fixes

- **strategy**: Ignore neutralised laps and require net-positive confirmation laps
  ([#107](https://github.com/artsworks/f1-pitwall/pull/107),
  [`1db3c84`](https://github.com/artsworks/f1-pitwall/commit/1db3c8466e28537f9b64a3b5923a0fe1ea713ba4))

### Features

- **strategy**: Wet-weather pit calls from projected net time gain
  ([#107](https://github.com/artsworks/f1-pitwall/pull/107),
  [`1db3c84`](https://github.com/artsworks/f1-pitwall/commit/1db3c8466e28537f9b64a3b5923a0fe1ea713ba4))


## v0.23.0 (2026-10-16)

### Bug Fixes

- **strategy**: Score cover and defend plans by cover decision
  ([#106](https://github.com/artsworks/f1-pitwall/pull/106),
  [`5e855c2`](https://github.com/artsworks/f1-pitwall/commit/5e855c2c4644bcbbd0500c39891cf86f27ea939c))

### Chores

- **deps**: Bump astral-sh/setup-uv ([#103](https://github.com/artsworks/f1-pitwall/pull/103),
  [`8db1455`](https://github.com/artsworks/f1-pitwall/commit/8db145574278652a2fe917c34c690d85a09ecf97))

### Features

- **strategy**: Recompute true rival under SC and skip owed stops in wet races
  ([#106](https://github.com/artsworks/f1-pitwall/pull/106),
  [`5e855c2`](https://github.com/artsworks/f1-pitwall/commit/5e855c2c4644bcbbd0500c39891cf86f27ea939c))

- **strategy**: Track the true rival across pit cycles
  ([#106](https://github.com/artsworks/f1-pitwall/pull/106),
  [`5e855c2`](https://github.com/artsworks/f1-pitwall/commit/5e855c2c4644bcbbd0500c39891cf86f27ea939c))


## v0.22.0 (2026-10-16)

### Bug Fixes

- **test**: Record pit rules without replay coverage
  ([#104](https://github.com/artsworks/f1-pitwall/pull/104),
  [`3c12031`](https://github.com/artsworks/f1-pitwall/commit/3c12031450c6e61e0a74bb49c91f6af24c5cc4d4))

### Features

- **strategy**: Cover or defend against an undercut from the car behind
  ([#104](https://github.com/artsworks/f1-pitwall/pull/104),
  [`3c12031`](https://github.com/artsworks/f1-pitwall/commit/3c12031450c6e61e0a74bb49c91f6af24c5cc4d4))

- **strategy**: Defend against undercuts from behind
  ([#104](https://github.com/artsworks/f1-pitwall/pull/104),
  [`3c12031`](https://github.com/artsworks/f1-pitwall/commit/3c12031450c6e61e0a74bb49c91f6af24c5cc4d4))


## v0.21.0 (2026-10-16)

### Documentation

- **strategy**: Document Monte Carlo plan agreement and tyre degradation
  ([#105](https://github.com/artsworks/f1-pitwall/pull/105),
  [`218518d`](https://github.com/artsworks/f1-pitwall/commit/218518d7d1f38bdb04483149cc694f3303704daf))

### Features

- **deg**: Traffic and thermal lap exclusion, quadratic deg with cliff solve
  ([#105](https://github.com/artsworks/f1-pitwall/pull/105),
  [`218518d`](https://github.com/artsworks/f1-pitwall/commit/218518d7d1f38bdb04483149cc694f3303704daf))

- **deg**: Traffic and thermal lap exclusion, quadratic deg, Monte Carlo plan confidence
  ([#105](https://github.com/artsworks/f1-pitwall/pull/105),
  [`218518d`](https://github.com/artsworks/f1-pitwall/commit/218518d7d1f38bdb04483149cc694f3303704daf))

- **strategy**: Monte Carlo pit plan agreement scales plan confidence
  ([#105](https://github.com/artsworks/f1-pitwall/pull/105),
  [`218518d`](https://github.com/artsworks/f1-pitwall/commit/218518d7d1f38bdb04483149cc694f3303704daf))


## v0.20.1 (2026-10-16)

### Bug Fixes

- Handle time rewinds and zero closing rates
  ([#102](https://github.com/artsworks/f1-pitwall/pull/102),
  [`b47a564`](https://github.com/artsworks/f1-pitwall/commit/b47a564f3fd9084e7d3b07ccf0bf1199fffe0f93))

- Log predicate evaluation failures ([#102](https://github.com/artsworks/f1-pitwall/pull/102),
  [`b47a564`](https://github.com/artsworks/f1-pitwall/commit/b47a564f3fd9084e7d3b07ccf0bf1199fffe0f93))

- Surface suppressed rule evaluation errors
  ([#102](https://github.com/artsworks/f1-pitwall/pull/102),
  [`b47a564`](https://github.com/artsworks/f1-pitwall/commit/b47a564f3fd9084e7d3b07ccf0bf1199fffe0f93))

- Surface swallowed rule and predicate errors, enforce BLE001, add rule replay coverage
  ([#102](https://github.com/artsworks/f1-pitwall/pull/102),
  [`b47a564`](https://github.com/artsworks/f1-pitwall/commit/b47a564f3fd9084e7d3b07ccf0bf1199fffe0f93))

### Chores

- Enforce BLE001 and remove dead declarations
  ([#102](https://github.com/artsworks/f1-pitwall/pull/102),
  [`b47a564`](https://github.com/artsworks/f1-pitwall/commit/b47a564f3fd9084e7d3b07ccf0bf1199fffe0f93))

### Testing

- Cache race_stream and precompile packet layouts
  ([#102](https://github.com/artsworks/f1-pitwall/pull/102),
  [`b47a564`](https://github.com/artsworks/f1-pitwall/commit/b47a564f3fd9084e7d3b07ccf0bf1199fffe0f93))

- Guard that every YAML rule has a replay test
  ([#102](https://github.com/artsworks/f1-pitwall/pull/102),
  [`b47a564`](https://github.com/artsworks/f1-pitwall/commit/b47a564f3fd9084e7d3b07ccf0bf1199fffe0f93))

- Replay coverage for rules without tests ([#102](https://github.com/artsworks/f1-pitwall/pull/102),
  [`b47a564`](https://github.com/artsworks/f1-pitwall/commit/b47a564f3fd9084e7d3b07ccf0bf1199fffe0f93))

- Shared Snapshot and SessionState factories
  ([#102](https://github.com/artsworks/f1-pitwall/pull/102),
  [`b47a564`](https://github.com/artsworks/f1-pitwall/commit/b47a564f3fd9084e7d3b07ccf0bf1199fffe0f93))


## v0.20.0 (2026-10-16)

### Bug Fixes

- **cleanup**: Credit imports only to the exact recording file
  ([#94](https://github.com/artsworks/f1-pitwall/pull/94),
  [`4bd4c08`](https://github.com/artsworks/f1-pitwall/commit/4bd4c081bcfc6d5837b482cecd340f22d5dc1b5e))

- **cli**: Learn only stable recordings in cleanup --learn
  ([#94](https://github.com/artsworks/f1-pitwall/pull/94),
  [`4bd4c08`](https://github.com/artsworks/f1-pitwall/commit/4bd4c081bcfc6d5837b482cecd340f22d5dc1b5e))

- **cli**: Make trim safe for same-path, zst and profile outputs
  ([#94](https://github.com/artsworks/f1-pitwall/pull/94),
  [`4bd4c08`](https://github.com/artsworks/f1-pitwall/commit/4bd4c081bcfc6d5837b482cecd340f22d5dc1b5e))

- **cli**: Show plain subcommand usage, simplify --help-all
  ([#94](https://github.com/artsworks/f1-pitwall/pull/94),
  [`4bd4c08`](https://github.com/artsworks/f1-pitwall/commit/4bd4c081bcfc6d5837b482cecd340f22d5dc1b5e))

- **cli**: Trim rejects unsafe output names and existing raw siblings
  ([#94](https://github.com/artsworks/f1-pitwall/pull/94),
  [`4bd4c08`](https://github.com/artsworks/f1-pitwall/commit/4bd4c081bcfc6d5837b482cecd340f22d5dc1b5e))

### Features

- Remove derive command, layer CLI help, add cleanup --learn
  ([#94](https://github.com/artsworks/f1-pitwall/pull/94),
  [`4bd4c08`](https://github.com/artsworks/f1-pitwall/commit/4bd4c081bcfc6d5837b482cecd340f22d5dc1b5e))

- Simplify CLI help and cleanup learning ([#94](https://github.com/artsworks/f1-pitwall/pull/94),
  [`4bd4c08`](https://github.com/artsworks/f1-pitwall/commit/4bd4c081bcfc6d5837b482cecd340f22d5dc1b5e))

- **cli**: Restore trim as an advanced command
  ([#94](https://github.com/artsworks/f1-pitwall/pull/94),
  [`4bd4c08`](https://github.com/artsworks/f1-pitwall/commit/4bd4c081bcfc6d5837b482cecd340f22d5dc1b5e))


## v0.19.0 (2026-10-16)

### Bug Fixes

- **radio**: A duplicate of the line on air merges into it
  ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

- **radio**: Add owner race grades and meet them in the dispatcher
  ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

- **radio**: Battle focus drops every info call
  ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

- **radio**: Battle focus drops P3 info only, keep P2 news such as lap one position
  ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

- **radio**: Drop calls that reach the age cap or deadline exactly
  ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

- **radio**: Keep driver replies when a finish or red flag call flushes the queue
  ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

- **radio**: Keep P2 info in focus, let tactical calls drop coaching and battle info
  ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

- **radio**: Replies never cut, execution cuts by priority or promotion, cut replies requeue only
  after a hazard ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

- **radio**: Safety leads and cuts promoted box calls, queue orders by priority inside a class
  ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

- **radio**: The newest decision wins an unscored conflict, drop decision_missed_s
  ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

- **rules**: Speak the contact check at once, the damage report or all clear supersedes it
  ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

- **rules**: Split the battle cooldown group by side and let box_now supersede box_in_n
  ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

- **rules**: The box call drops the tyre life line it carries
  ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

- **rules**: Weigh pit risk once, score the overcut by the optimiser minimum, let the corner cost
  line supersede praise ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

### Features

- **radio**: Tactical lines join a digest on a quiet stretch
  ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

- **rules**: Add the contradicts relation, puncture, fuel and contact checks drop the lines they
  contradict ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

### Testing

- Add owner race grading batch 4 to radio workbook
  ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

- Apply owner regrade of g003 and g006 ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

- Classify remaining batch 4 radio mismatches
  ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

- Regrade batch 4 radio scenarios with the pit wall priority model
  ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

- **radio**: Encode hypothetical rules on packaged rules and add the relations they need
  ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))

- **radio**: Regrade the last five scenarios to the dispatcher output
  ([#99](https://github.com/artsworks/f1-pitwall/pull/99),
  [`86b17bf`](https://github.com/artsworks/f1-pitwall/commit/86b17bfb38f4a128bd4cbc255ea6c55beadbd7e8))


## v0.18.0 (2026-10-15)

### Features

- **tracks**: Promote learned overlays from the 2026-10-16 pack
  ([#100](https://github.com/artsworks/f1-pitwall/pull/100),
  [`4290e8e`](https://github.com/artsworks/f1-pitwall/commit/4290e8e4459b00d9bd1b05992a16e9dd9e5270a4))


## v0.17.0 (2026-10-15)

### Bug Fixes

- **speech**: Drop failed OmniVoice calls when Piper is missing
  ([#98](https://github.com/artsworks/f1-pitwall/pull/98),
  [`db96ab1`](https://github.com/artsworks/f1-pitwall/commit/db96ab1535f70483ded852af34a35c2dd43cfbba))

### Features

- **speech**: Remove the SAPI speech engine ([#98](https://github.com/artsworks/f1-pitwall/pull/98),
  [`db96ab1`](https://github.com/artsworks/f1-pitwall/commit/db96ab1535f70483ded852af34a35c2dd43cfbba))


## v0.16.0 (2026-10-15)

### Features

- **learning**: Run upkeep at session end with progress lines
  ([#97](https://github.com/artsworks/f1-pitwall/pull/97),
  [`3ce3da6`](https://github.com/artsworks/f1-pitwall/commit/3ce3da6987fc9894b4b82a78c27707f59fdf8aa9))


## v0.15.0 (2026-10-14)

### Features

- **learning**: Write track overlays during startup upkeep
  ([#96](https://github.com/artsworks/f1-pitwall/pull/96),
  [`941a69e`](https://github.com/artsworks/f1-pitwall/commit/941a69e03dc705e09f3013b4871afadf1a850f2c))


## v0.14.1 (2026-10-14)

### Bug Fixes

- **input**: Require a 2 s hold to toggle radio silence
  ([#95](https://github.com/artsworks/f1-pitwall/pull/95),
  [`16eae48`](https://github.com/artsworks/f1-pitwall/commit/16eae486ea154ef79901de1e99ab4c05b11d7acc))

### Chores

- **cli**: Write debriefs to debriefs/ instead of the repo root
  ([#92](https://github.com/artsworks/f1-pitwall/pull/92),
  [`092c274`](https://github.com/artsworks/f1-pitwall/commit/092c274ddcf17c8dadce4afcb758245806bca31c))

### Documentation

- **cli**: Add a benefit line and an example to every command's -h
  ([#93](https://github.com/artsworks/f1-pitwall/pull/93),
  [`783356d`](https://github.com/artsworks/f1-pitwall/commit/783356db4347d0f9dfeb067584add188ff98479a))


## v0.14.0 (2026-10-13)

### Chores

- **audio**: Log OmniVoice render timing and add --log-level
  ([#89](https://github.com/artsworks/f1-pitwall/pull/89),
  [`7f0dc4f`](https://github.com/artsworks/f1-pitwall/commit/7f0dc4fd3883585cac6d50964eea139e4e7c737d))

### Documentation

- Rewrap the voice warm paragraph ([#90](https://github.com/artsworks/f1-pitwall/pull/90),
  [`22285bd`](https://github.com/artsworks/f1-pitwall/commit/22285bde64b3dfad8cb24ac347ea0f6b758315d5))

- State the startup prerender once per engine section
  ([#90](https://github.com/artsworks/f1-pitwall/pull/90),
  [`22285bd`](https://github.com/artsworks/f1-pitwall/commit/22285bde64b3dfad8cb24ac347ea0f6b758315d5))

### Features

- **audio**: Pre-render startup lines and widen the voice warm list
  ([#90](https://github.com/artsworks/f1-pitwall/pull/90),
  [`22285bd`](https://github.com/artsworks/f1-pitwall/commit/22285bde64b3dfad8cb24ac347ea0f6b758315d5))

- **audio**: Skip names and measured values in voice warm --replay
  ([#90](https://github.com/artsworks/f1-pitwall/pull/90),
  [`22285bd`](https://github.com/artsworks/f1-pitwall/commit/22285bde64b3dfad8cb24ac347ea0f6b758315d5))


## v0.13.0 (2026-10-13)

### Features

- **audio**: Wait for OmniVoice before Piper provisional audio
  ([#88](https://github.com/artsworks/f1-pitwall/pull/88),
  [`06e7262`](https://github.com/artsworks/f1-pitwall/commit/06e7262adddbc57578ed9e5983afe376b3add370))


## v0.12.0 (2026-10-13)

### Documentation

- **mockup**: Add looping demo race to the reimagined dashboard
  ([#86](https://github.com/artsworks/f1-pitwall/pull/86),
  [`a5896d7`](https://github.com/artsworks/f1-pitwall/commit/a5896d72b632ee4fdf234e9df04aa93e309a9b57))

### Features

- **audio**: Send only text to OmniVoice locked server
  ([#87](https://github.com/artsworks/f1-pitwall/pull/87),
  [`3cdbf65`](https://github.com/artsworks/f1-pitwall/commit/3cdbf65d8bcaf6e1efcd59f180f4d4f36f0f1a1b))

### Refactoring

- **config**: Drop unused OmniVoice settings fields
  ([#87](https://github.com/artsworks/f1-pitwall/pull/87),
  [`3cdbf65`](https://github.com/artsworks/f1-pitwall/commit/3cdbf65d8bcaf6e1efcd59f180f4d4f36f0f1a1b))


## v0.11.0 (2026-10-13)

### Bug Fixes

- **audio**: Close phrase-cache temp fd before writing
  ([#73](https://github.com/artsworks/f1-pitwall/pull/73),
  [`04ee075`](https://github.com/artsworks/f1-pitwall/commit/04ee075e7037bf37e06d5162abc56ae2c6ad8038))

- **audio**: Handle playback and fallback edge cases
  ([#73](https://github.com/artsworks/f1-pitwall/pull/73),
  [`04ee075`](https://github.com/artsworks/f1-pitwall/commit/04ee075e7037bf37e06d5162abc56ae2c6ad8038))

- **audio**: Harden OmniVoice fallback, warm/say engine and phrase cache
  ([#73](https://github.com/artsworks/f1-pitwall/pull/73),
  [`04ee075`](https://github.com/artsworks/f1-pitwall/commit/04ee075e7037bf37e06d5162abc56ae2c6ad8038))

- **audio**: Route fallback callbacks and warm selected engine
  ([#73](https://github.com/artsworks/f1-pitwall/pull/73),
  [`04ee075`](https://github.com/artsworks/f1-pitwall/commit/04ee075e7037bf37e06d5162abc56ae2c6ad8038))

- **voice**: Restore pywin32 type-ignore comments
  ([#73](https://github.com/artsworks/f1-pitwall/pull/73),
  [`04ee075`](https://github.com/artsworks/f1-pitwall/commit/04ee075e7037bf37e06d5162abc56ae2c6ad8038))

### Documentation

- Focus the landing page and move dev docs behind a developer guide
  ([#84](https://github.com/artsworks/f1-pitwall/pull/84),
  [`f535e5a`](https://github.com/artsworks/f1-pitwall/commit/f535e5a26fdc58bb0aa8ceb6d30c727cba1f73fd))

- Trim Design and Reference sidebar links to core docs
  ([#84](https://github.com/artsworks/f1-pitwall/pull/84),
  [`f535e5a`](https://github.com/artsworks/f1-pitwall/commit/f535e5a26fdc58bb0aa8ceb6d30c727cba1f73fd))

- **audio**: Document the speech engine contract
  ([#73](https://github.com/artsworks/f1-pitwall/pull/73),
  [`04ee075`](https://github.com/artsworks/f1-pitwall/commit/04ee075e7037bf37e06d5162abc56ae2c6ad8038))

- **audio**: State the callback order in the engine skill
  ([#73](https://github.com/artsworks/f1-pitwall/pull/73),
  [`04ee075`](https://github.com/artsworks/f1-pitwall/commit/04ee075e7037bf37e06d5162abc56ae2c6ad8038))

### Features

- **audio**: Add opt-in OmniVoice TTS backend
  ([#73](https://github.com/artsworks/f1-pitwall/pull/73),
  [`04ee075`](https://github.com/artsworks/f1-pitwall/commit/04ee075e7037bf37e06d5162abc56ae2c6ad8038))

- **audio**: Add vendor-independent speaker contract
  ([#73](https://github.com/artsworks/f1-pitwall/pull/73),
  [`04ee075`](https://github.com/artsworks/f1-pitwall/commit/04ee075e7037bf37e06d5162abc56ae2c6ad8038))

- **audio**: Add vendor-independent speech engine contract
  ([#73](https://github.com/artsworks/f1-pitwall/pull/73),
  [`04ee075`](https://github.com/artsworks/f1-pitwall/commit/04ee075e7037bf37e06d5162abc56ae2c6ad8038))


## v0.10.0 (2026-10-13)

### Documentation

- Add AGENTS.md with skills and do-not-commit list
  ([#83](https://github.com/artsworks/f1-pitwall/pull/83),
  [`e401a12`](https://github.com/artsworks/f1-pitwall/commit/e401a1277ca312bb4974e086e114a6df8bb7a46f))

- **skills**: Add track overlay sync skill ([#83](https://github.com/artsworks/f1-pitwall/pull/83),
  [`e401a12`](https://github.com/artsworks/f1-pitwall/commit/e401a1277ca312bb4974e086e114a6df8bb7a46f))

### Features

- **tracks**: Promote learned fuel and thresholds for tracks 0, 5, 7, 10, 17
  ([#83](https://github.com/artsworks/f1-pitwall/pull/83),
  [`e401a12`](https://github.com/artsworks/f1-pitwall/commit/e401a1277ca312bb4974e086e114a6df8bb7a46f))


## v0.9.0 (2026-10-13)

### Features

- **radio**: Drop calls older than 10 s, split voice queue and TTS latency
  ([#81](https://github.com/artsworks/f1-pitwall/pull/81),
  [`ce1ea88`](https://github.com/artsworks/f1-pitwall/commit/ce1ea880f066bf8403ee17ae90afcf2680244329))

### Testing

- Drop Windows-only test tweaks unrelated to the age cap
  ([#81](https://github.com/artsworks/f1-pitwall/pull/81),
  [`ce1ea88`](https://github.com/artsworks/f1-pitwall/commit/ce1ea880f066bf8403ee17ae90afcf2680244329))


## v0.8.0 (2026-10-13)

### Documentation

- **skills**: Add replay history and press timing notes for dashboard tests
  ([#79](https://github.com/artsworks/f1-pitwall/pull/79),
  [`2be063e`](https://github.com/artsworks/f1-pitwall/commit/2be063e4afd312e588ac84cb3ee9f3050c0830f6))

### Features

- **quali**: Confirm push laps flagged as cool
  ([#79](https://github.com/artsworks/f1-pitwall/pull/79),
  [`2be063e`](https://github.com/artsworks/f1-pitwall/commit/2be063e4afd312e588ac84cb3ee9f3050c0830f6))


## v0.7.1 (2026-10-13)

### Bug Fixes

- **quali**: Gate cool-lap pushes on projected fuel
  ([#78](https://github.com/artsworks/f1-pitwall/pull/78),
  [`3a3c9f2`](https://github.com/artsworks/f1-pitwall/commit/3a3c9f2f348380707fe76112e290733740680340))

- **quali**: Reserve cool + hot fuel for extra cool laps and retries
  ([#78](https://github.com/artsworks/f1-pitwall/pull/78),
  [`3a3c9f2`](https://github.com/artsworks/f1-pitwall/commit/3a3c9f2f348380707fe76112e290733740680340))

### Continuous Integration

- Skip docs-only runs, cancel superseded PR runs, skip non-releasing release jobs
  ([#82](https://github.com/artsworks/f1-pitwall/pull/82),
  [`4c45f95`](https://github.com/artsworks/f1-pitwall/commit/4c45f956356a28af6442418fc10e1fbd9b79479f))


## v0.7.0 (2026-10-13)

### Bug Fixes

- **web**: Fit last lap, energy and damage text in the tiles
  ([#77](https://github.com/artsworks/f1-pitwall/pull/77),
  [`dbbe8ca`](https://github.com/artsworks/f1-pitwall/commit/dbbe8cac2c641e07ef4b464a4a7cb41b6b912f41))

### Documentation

- Refresh dashboard screens for last two laps tile
  ([#77](https://github.com/artsworks/f1-pitwall/pull/77),
  [`dbbe8ca`](https://github.com/artsworks/f1-pitwall/commit/dbbe8cac2c641e07ef4b464a4a7cb41b6b912f41))

- Refresh dashboard screens for per-lap rows
  ([#77](https://github.com/artsworks/f1-pitwall/pull/77),
  [`dbbe8ca`](https://github.com/artsworks/f1-pitwall/commit/dbbe8cac2c641e07ef4b464a4a7cb41b6b912f41))

### Features

- **web**: Show last three laps with two sector comparison rows
  ([#77](https://github.com/artsworks/f1-pitwall/pull/77),
  [`dbbe8ca`](https://github.com/artsworks/f1-pitwall/commit/dbbe8cac2c641e07ef4b464a4a7cb41b6b912f41))

- **web**: Show last two laps with sector deltas, drop energy tile
  ([#77](https://github.com/artsworks/f1-pitwall/pull/77),
  [`dbbe8ca`](https://github.com/artsworks/f1-pitwall/commit/dbbe8cac2c641e07ef4b464a4a7cb41b6b912f41))

- **web**: Show per-lap rows with lap and sector deltas
  ([#77](https://github.com/artsworks/f1-pitwall/pull/77),
  [`dbbe8ca`](https://github.com/artsworks/f1-pitwall/commit/dbbe8cac2c641e07ef4b464a4a7cb41b6b912f41))

- **web**: Shrink damage to a strip and add a last laps tile
  ([#77](https://github.com/artsworks/f1-pitwall/pull/77),
  [`dbbe8ca`](https://github.com/artsworks/f1-pitwall/commit/dbbe8cac2c641e07ef4b464a4a7cb41b6b912f41))

- **web**: Shrink damage to a strip and add last lap and energy tiles
  ([#77](https://github.com/artsworks/f1-pitwall/pull/77),
  [`dbbe8ca`](https://github.com/artsworks/f1-pitwall/commit/dbbe8cac2c641e07ef4b464a4a7cb41b6b912f41))


## v0.6.0 (2026-10-12)

### Bug Fixes

- **quali**: Learn battery use per compound ([#76](https://github.com/artsworks/f1-pitwall/pull/76),
  [`c7d8da3`](https://github.com/artsworks/f1-pitwall/commit/c7d8da395483b931ae3f2ee95e07e4a5fdd0f8d5))

### Features

- **quali**: Lower battery floor on inters and wets for back-to-back hot laps
  ([#76](https://github.com/artsworks/f1-pitwall/pull/76),
  [`c7d8da3`](https://github.com/artsworks/f1-pitwall/commit/c7d8da395483b931ae3f2ee95e07e4a5fdd0f8d5))


## v0.5.1 (2026-10-12)

### Bug Fixes

- Write and read text files as utf-8 so Windows cp1252 no longer crashes debrief
  ([#80](https://github.com/artsworks/f1-pitwall/pull/80),
  [`06a1140`](https://github.com/artsworks/f1-pitwall/commit/06a11401dbea7786202ee804fb04a62ed1d73c1d))


## v0.5.0 (2026-10-12)

### Features

- **voice**: Make voice warm phrase count configurable via speech.warm_phrases
  ([#75](https://github.com/artsworks/f1-pitwall/pull/75),
  [`404fdc4`](https://github.com/artsworks/f1-pitwall/commit/404fdc40462d63a20ca8c4054d48ca61db2a0905))


## v0.4.0 (2026-10-12)

### Bug Fixes

- **server**: State frames carry the engine's processed snapshot
  ([#74](https://github.com/artsworks/f1-pitwall/pull/74),
  [`c9ac551`](https://github.com/artsworks/f1-pitwall/commit/c9ac551fc2ccba341286e80197e5c0fe0dcc044c))

- **state**: Drop implausible second-car gaps
  ([#74](https://github.com/artsworks/f1-pitwall/pull/74),
  [`c9ac551`](https://github.com/artsworks/f1-pitwall/commit/c9ac551fc2ccba341286e80197e5c0fe0dcc044c))

- **state**: Report first crossing minute for weather crossover
  ([#74](https://github.com/artsworks/f1-pitwall/pull/74),
  [`c9ac551`](https://github.com/artsworks/f1-pitwall/commit/c9ac551fc2ccba341286e80197e5c0fe0dcc044c))

- **web**: Battle rows follow battle.mode, plan C only under SC/VSC
  ([#74](https://github.com/artsworks/f1-pitwall/pull/74),
  [`c9ac551`](https://github.com/artsworks/f1-pitwall/commit/c9ac551fc2ccba341286e80197e5c0fe0dcc044c))

- **web**: Cool-down last lap and pole gap, phone review layout
  ([#74](https://github.com/artsworks/f1-pitwall/pull/74),
  [`c9ac551`](https://github.com/artsworks/f1-pitwall/commit/c9ac551fc2ccba341286e80197e5c0fe0dcc044c))

- **web**: Restore phone radio header wrap and keep the tyre row below the phone banner
  ([#74](https://github.com/artsworks/f1-pitwall/pull/74),
  [`c9ac551`](https://github.com/artsworks/f1-pitwall/commit/c9ac551fc2ccba341286e80197e5c0fe0dcc044c))

### Documentation

- One-screen dashboard docs and site screenshots
  ([#74](https://github.com/artsworks/f1-pitwall/pull/74),
  [`c9ac551`](https://github.com/artsworks/f1-pitwall/commit/c9ac551fc2ccba341286e80197e5c0fe0dcc044c))

- Resize box-call hero to 1920x1080 ([#74](https://github.com/artsworks/f1-pitwall/pull/74),
  [`c9ac551`](https://github.com/artsworks/f1-pitwall/commit/c9ac551fc2ccba341286e80197e5c0fe0dcc044c))

- Retake box-call hero on the desktop layout
  ([#74](https://github.com/artsworks/f1-pitwall/pull/74),
  [`c9ac551`](https://github.com/artsworks/f1-pitwall/commit/c9ac551fc2ccba341286e80197e5c0fe0dcc044c))

- Retake phone race and quali out-lap shots ([#74](https://github.com/artsworks/f1-pitwall/pull/74),
  [`c9ac551`](https://github.com/artsworks/f1-pitwall/commit/c9ac551fc2ccba341286e80197e5c0fe0dcc044c))

- Retake phone race shot ([#74](https://github.com/artsworks/f1-pitwall/pull/74),
  [`c9ac551`](https://github.com/artsworks/f1-pitwall/commit/c9ac551fc2ccba341286e80197e5c0fe0dcc044c))

- Retake phone shots and update final-lap caption
  ([#74](https://github.com/artsworks/f1-pitwall/pull/74),
  [`c9ac551`](https://github.com/artsworks/f1-pitwall/commit/c9ac551fc2ccba341286e80197e5c0fe0dcc044c))

### Features

- **engine**: Page input resets to the race layout
  ([#74](https://github.com/artsworks/f1-pitwall/pull/74),
  [`c9ac551`](https://github.com/artsworks/f1-pitwall/commit/c9ac551fc2ccba341286e80197e5c0fe0dcc044c))

- **server**: Add dashboard payload fields for reimagined dashboard
  ([#74](https://github.com/artsworks/f1-pitwall/pull/74),
  [`c9ac551`](https://github.com/artsworks/f1-pitwall/commit/c9ac551fc2ccba341286e80197e5c0fe0dcc044c))

- **web**: Rebuild dashboard on the reimagined single-screen layout
  ([#74](https://github.com/artsworks/f1-pitwall/pull/74),
  [`c9ac551`](https://github.com/artsworks/f1-pitwall/commit/c9ac551fc2ccba341286e80197e5c0fe0dcc044c))


## v0.3.0 (2026-10-12)

### Features

- **server**: Add dashboard payload fields for reimagined dashboard
  ([#72](https://github.com/artsworks/f1-pitwall/pull/72),
  [`250b550`](https://github.com/artsworks/f1-pitwall/commit/250b55040911def5b9dcbfb14c515f5380a6596c))


## v0.2.0 (2026-10-12)

### Continuous Integration

- Semantic-release versioning, CHANGELOG and PR-title lint
  ([#67](https://github.com/artsworks/f1-pitwall/pull/67),
  [`057af9f`](https://github.com/artsworks/f1-pitwall/commit/057af9fbeab0546413096aa7daf6d289a769b884))

### Documentation

- Refresh dashboard screenshots and tighten docs
  ([#69](https://github.com/artsworks/f1-pitwall/pull/69),
  [`4836c74`](https://github.com/artsworks/f1-pitwall/commit/4836c74a8081595a3f5cac4a645496ca4ee26695))

- **mockups**: Add multi-car battle rows with scrap and sandwich previews
  ([#71](https://github.com/artsworks/f1-pitwall/pull/71),
  [`de73828`](https://github.com/artsworks/f1-pitwall/commit/de73828b30ff249986ae6be0810c30f14a50b119))

- **mockups**: Add reimagined race-engineer dashboard mockup
  ([#71](https://github.com/artsworks/f1-pitwall/pull/71),
  [`de73828`](https://github.com/artsworks/f1-pitwall/commit/de73828b30ff249986ae6be0810c30f14a50b119))

- **mockups**: Add tyre trend, window meter, condition tags and lock-up border
  ([#71](https://github.com/artsworks/f1-pitwall/pull/71),
  [`de73828`](https://github.com/artsworks/f1-pitwall/commit/de73828b30ff249986ae6be0810c30f14a50b119))

- **mockups**: Add weather icons to the weather tile
  ([#71](https://github.com/artsworks/f1-pitwall/pull/71),
  [`de73828`](https://github.com/artsworks/f1-pitwall/commit/de73828b30ff249986ae6be0810c30f14a50b119))

- **mockups**: Colour-coded tyre trend arrow in place of status word, bigger wear value
  ([#71](https://github.com/artsworks/f1-pitwall/pull/71),
  [`de73828`](https://github.com/artsworks/f1-pitwall/commit/de73828b30ff249986ae6be0810c30f14a50b119))

- **mockups**: Show weather crossover as tile marker and safety card
  ([#71](https://github.com/artsworks/f1-pitwall/pull/71),
  [`de73828`](https://github.com/artsworks/f1-pitwall/commit/de73828b30ff249986ae6be0810c30f14a50b119))

- **mockups**: Shrink banner call text ([#71](https://github.com/artsworks/f1-pitwall/pull/71),
  [`de73828`](https://github.com/artsworks/f1-pitwall/commit/de73828b30ff249986ae6be0810c30f14a50b119))

### Features

- Stream Piper audio to the browser in replay --serve
  ([#70](https://github.com/artsworks/f1-pitwall/pull/70),
  [`b20c8e8`](https://github.com/artsworks/f1-pitwall/commit/b20c8e891fde454d03d557fcff3ff1e3473d39e1))


## v0.1.0 (2026-10-11)

First version. It covers all work up to milestone M4 in [docs/status.md](docs/status.md).

### Telemetry and replay

- UDP ingest for the F1 26 `2026` format, with a session model that the rules read on each tick.
- Recording to `.f1bin` and `.f1bin.zst` with an index, recording profiles, and replay at any speed with the same decisions.
- Synthetic recordings and `pitwall bench` for scenario tests.

### Qualifying

- Traffic-aware release advice, abort guidance and a push, cool, box run plan.
- Fuel, battery and tyre-pressure reminders, a next-lap invalidation call and a teammate benchmark row.

### Race strategy

- Plans A, B and C, pit windows, and undercut and overcut calls.
- Safety-car and VSC stop advice, plan updates after a stop, and battle calls for overtake mode.
- Tyre life from worst-corner wear and pace cliff, plus fuel and ERS calls from live budgets.

### Learning loop

- Session grading, `pitwall calibrate`, `pitwall evaluate`, `pitwall propose` and `pitwall stats --learned`.
- Upkeep on each `pitwall start` refits track priors and rule cooldowns.
- Debrief as a standalone HTML export and an editable `/debrief` page.

### Voice and dashboard

- Speech through Piper or Windows SAPI, a phrase cache, and radio scheduling by urgency.
- Second-monitor dashboard, a `/radio` log view, a phone radio PWA, wheel-button gestures and voice input.

### Tooling

- `pitwall doctor`, setup advisor, cleanup and maintenance commands, and a watchdog that restarts a stalled engine.
- CI with Ruff, mypy, a start smoke test, and fast and full pytest tiers.
