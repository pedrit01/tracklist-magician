# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Working rules

- **Languages:**
  - Always reply to the user in **Spanish**.
  - Write commit messages in **English**.
  - Write code comments and docstrings in **Spanish**.
  - Write docs, CLI help, UI text and any other user-facing message in **Spanish**.
- **Docker only, nothing installed on the host Mac.** Don't install Python, pip packages, npm packages, uv, Homebrew formulas or anything else on the host, and don't create a local venv or `node_modules`. Run tests, builds and the project itself inside Docker containers. The user starts OrbStack (the Docker daemon) themselves, so if it isn't running, ask them to start it.
- **Write code for humans.** Prefer clear names, small functions and straightforward control flow over clever or compact code. Add comments only where the *why* isn't obvious. Keep it maintainable: no needless abstractions, and follow the existing structure and style.
- **Never commit automatically.** Don't run `git commit` (or push) unless the user explicitly asks. At the end of each iteration, give a suggested commit message. Give **only the message**, without `git add`, `git commit` or any other git command, for example:

  ```
  [add] <short summary>

  <optional details>
  ```

- **Commit message format:** start the subject with a tag in square brackets, then a short summary in English. Tags:
  - `[add]`: new feature or files.
  - `[fix]`: bug fix.
  - `[update]`: change or improvement to something that already exists.
  - `[refactor]`: restructuring with no change in behaviour.
  - `[docs]`: documentation only.
  - `[test]`: tests only.
  - `[ci]`: CI workflows.
  - `[chore]`: maintenance, such as dependencies, config or tooling.

  Example: `[add] GitHub Actions workflow for tests and Docker image`.
- **Branches:** create working branches from `develop` (`git checkout -b feat/<name> develop`) and open pull requests against `develop`, not `main`.
- **Plan behaviour changes with OpenSpec.** Propose them under `openspec/changes/` before implementing. Current specs live in `openspec/specs/` and finished changes go to `openspec/changes/archive/`. Artifacts are written in Spanish, keeping the structural headings and SHALL/MUST keywords in English (see `openspec/config.yaml`).

## Project

Tracklist Magician is a single-user web app that runs in Docker. It takes the link of a DJ set (YouTube, SoundCloud or Mixcloud), recognizes its tracks with the user's own music and with an interchangeable engine (Shazam by default, AudD optional) and exports the tracklist in the format that the sibling project fake-music-hunter imports.

It is being built from the OpenSpec changes in `openspec/changes/`, starting with `add-dj-set-tracklists/`: `specs/` says what it must do, `design.md` how, and `tasks.md` what is done. Read them before implementing. `replica/recon.md` has what is known about TrackId.net, the reference app; never copy its brand, texts or design.

## Commands

The dev image holds the dependencies and the repo is mounted at `/app`, so rebuild only when `requirements*.txt` or `docker/install-olaf.sh` change.

```bash
docker build -f docker/dev.Dockerfile -t tlm-dev .

docker run --rm -v "$PWD":/app tlm-dev pytest
docker run --rm -v "$PWD":/app tlm-dev pytest tests/web/test_app.py::test_health
docker run --rm -v "$PWD":/app tlm-dev pytest -m live     # real services over the internet, excluded by default

# API at http://localhost:8001 (OpenAPI at /docs)
docker run --rm -p 127.0.0.1:8001:8001 -v "$PWD":/app tlm-dev python -m src.web
```

Frontend (`frontend/`, React + TypeScript + Vite). `node_modules` lives in the `tlm-node-modules` Docker volume, never on the host:

```bash
docker run --rm -v "$PWD/frontend":/app -v tlm-node-modules:/app/node_modules -w /app node:22-alpine npm ci
docker run --rm -v "$PWD/frontend":/app -v tlm-node-modules:/app/node_modules -w /app node:22-alpine npm run build   # tsc + vite → frontend/dist
docker run --rm -v "$PWD/frontend":/app -v tlm-node-modules:/app/node_modules -w /app node:22-alpine npm test        # vitest

docker/e2e.sh              # Playwright + axe against the real app with a scripted engine
docker/e2e.sh tracklist    # a single spec file
```

The production image (`Dockerfile`, `docker-compose.yml`) runs as an unprivileged user on a read-only filesystem: only `/data` and `/tmp` are writable. `docker compose up -d` serves the published image of the version pinned in `docker-compose.yml`, and `docker compose up -d --build` builds and serves the working copy, on the same port 8001. To release, follow "Publicar una versión" in `README.md`.

To serve the built interface, add `-e TLM_STATIC_DIR=/app/frontend/dist` to the API command. To use a music library, add `-v /Volumes:/host/Volumes:ro -e TLM_MUSIC_DIR=/Volumes/<disk>/<folder>`.

There is no linter or formatter configured.

## Architecture

- `src/core/` is pure logic (sampling, merging, titles, the tracklist published in the description, export). It must not import other project packages, the network, FastAPI or SQLite; `tests/core/test_isolation.py` enforces it.
- `src/engines/` holds the recognition engines behind one interface, and `src/sources/` validates links and gets the audio.
- `src/library/` indexes the user's music and searches it with Olaf, an external program pinned by version and checksum in `docker/install-olaf.sh`. `web/library.py` keeps the index up to date in the background. Each pass of an analysis searches the library first and asks the engine only about the rest. Never write to the music folder, and only mount it read-only.
- `src/process.py` runs external programs (ffmpeg, yt-dlp, Olaf) and kills them when the task is cancelled.
- `src/web/` is the FastAPI service. `create_app(settings)` builds the app and `python -m src.web` starts it with a single process, because running jobs live in memory.
- `frontend/src/api/types.ts` mirrors `src/web/schemas.py` by hand: change both together. `useLiveSet` follows a running job over SSE and falls back to polling.
- The tracklist is saved after every answered clip, so `sets.active_job_id` can point to an analysis that is running, failed or cancelled. A complete tracklist is only replaced by another complete one (`Store.save_progress`).
- Settings are `TLM_*` environment variables (`web/settings.py`). Error messages name the variable but never its value, so the AudD token can't reach the logs.
- Every API error is `{"code", "message"}` with the message in Spanish. Raise `ApiError` for expected ones (`web/errors.py`).
