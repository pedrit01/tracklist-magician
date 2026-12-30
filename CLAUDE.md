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

## Project status

The repository has no code yet: no stack, commands or architecture have been decided. When they are, replace this section with the project description, the Docker commands (build, run, all tests, a single test) and the architecture.
