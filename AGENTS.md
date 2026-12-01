# Agent notes

## Skills

Each skill is a `SKILL.md` file under `.agents/skills/`.

- `engineering-principles`: coding rules for every change in this repo.
- `testing-dashboard`: browser checks of the dashboard and radio pages with real replay recordings.
- `tts-engine-contract`: the speech engine contract, capability wiring, WAV rules and required tests. Read it before you change `src/pitwall/audio/` or speaker wiring.
- `track-overlay-sync`: promote learned values from `~/.pitwall/tracks/*.yaml` or `learning-latest.json` into `src/pitwall/config/defaults/tracks/` by running `scripts/sync_track_overlays.py`.

## Speech engines

A speech engine (TTS) change must keep these working:

- the dispatcher call lifecycle
- dashboard telemetry
- local playback
- browser audio streaming
- replay

Do not add engine-specific checks, such as `isinstance` on an engine class or a test on an engine name, to `src/pitwall/cli/serve.py`, `src/pitwall/cli/recordings.py` or `src/pitwall/server/`. Use the capability flags and `wire_speaker()` from `src/pitwall/audio/speaker.py`.

## Tests

A serial `uv run pytest` takes more than 60 minutes. Run pytest in parallel. The tests do not need real recordings.

- After each change, run the fast tests: `uv run pytest -m "not slow and not replay" -n auto --dist loadfile`
- Before you finish, scope additional tests to what changed:
  - Run any `slow` or `replay` test files that directly cover the touched subsystem.
  - Run `uv run pytest -m "replay and not slow" -n auto --dist loadfile` when touching ingest, derivation, replay, engine, or dispatcher code.
  - Run the full suite (`uv run pytest -n auto --dist loadfile`) only for cross-cutting changes to core engine, strategy, rules, replay, learning, or calibration (or when unsure of blast radius).
- To debug one test, run it by node ID without `-n`.

## Git hooks

Commits run `ruff check --fix` and `ruff format` on staged Python files through `pre-commit` (config in `.pre-commit-config.yaml`). The hooks call `uv run`, so sync the environment first. After `uv sync`, install the hook once per clone with `uv run pre-commit install`. The hooks rewrite files in place, so re-stage and commit again when they do.

## Do not commit

These files are personal state or large local data. `.gitignore` covers most of them. Stage files by path and do not use `git add -A`.

- Recordings: `*.f1bin`, `*.f1bin.zst`, `*.f1idx`, `recordings/` and `recordings-bench/`.
- Databases: `*.sqlite`, `*.db` and their `-wal` and `-shm` files.
- Learning output: `learnings/`, including `learning-latest.json`.
- Session digests from `~/.pitwall/digests/`.
- Decision logs: `decisions/` and `*.decisions.jsonl`.
- Voice models: `voices/` and `*.onnx`.

## Bench

A full `pitwall bench` run replays every scenario, takes many minutes and uses a large share of the ACU allowance. CI cannot run the bench, because recordings stay out of git.

In a cloud session:

- Run only `pitwall bench --only <id> ...` with the scenarios that your change touches. For example, a fix to the overcut rule runs `--only brazil-overcut`.
- Do not run the bench without `--only`.
- Do not pass `--update-baseline` or `--accept-changes`.

The repo owner runs the full bench and updates the baseline on a machine that has the recordings. Read the output that the repo owner pastes.
