---
name: release-terminal
description: >-
  Releases a new version of Macro Quant Terminal with mandatory backups,
  modular web bundling, integrity verification, patch notes, handoff updates,
  GitHub Actions rebase handling, and Git rollback tagging. Use this skill
  when shipping, releasing, tagging, or deploying changes to this repository.
---

# Release Macro Quant Terminal

Follow this exact sequence for every release in `macro-valley-model` (Windows PowerShell 5.1; use `.venv\Scripts\python.exe`).

## Steps

1. **Pre-edit backup (mandatory)**
   Copy every file you will edit to your session scratch directory as `backup_<prev_ver>_<filename>` before modifying code.

2. **Bump version in one place**
   Update `TERMINAL_VERSION` in `engine/config.py`:
   - Patch/polish/refactor/bugfix → bump 3rd digit (e.g., `v3.5.2` → `v3.5.3`).
   - Major feature module → bump 2nd digit (e.g., `v3.5.2` → `v3.6`).

3. **Build the self-contained HTML bundle**
   Never hand-edit `docs/index.html` or embed raw CSS/JS back into Python f-strings. Edit `web/styles/terminal.css`, `web/js/01..05_*.js`, `engine/*.py`, or `api/*.js`, then rebuild from the existing cloud `state/`:
   ```powershell
   .venv\Scripts\python.exe engine\build_quant_command_center.py
   Copy-Item outputs\quant_command_center.html docs\index.html -Force
   ```

4. **Run the permanent integrity gate**
   ```powershell
   .venv\Scripts\python.exe scripts\verify_terminal.py
   ```
   Must exit `0` with `ALL CHECKS PASSED`. Fix every reported issue before committing.

5. **Update release docs**
   - Prepend the new version section to `PATCH_NOTES.md`.
   - Update `HANDOFF.md` (`Version`, `Branch / Tag`, `Recent Milestones`, `Suggested Next Steps`).
   - Confirm zero secrets exist in changed files.

6. **Stage allowlisted files, commit, tag, and push**
   Check `git status --short` first. **NEVER** stage `data/`, `outputs/`, `secrets/`, `engine/kis_paper_trader.py`, or local-overwritten `state/`.
   ```powershell
   git add <explicit tracked files>
   git commit -m "<type>(<ver>): <concise summary>"
   git tag <ver>
   git push origin main --tags
   ```

7. **Handle hourly GitHub Actions conflict (if push is rejected)**
   ```powershell
   git pull --rebase origin main
   # If docs/index.html conflicts, rebuild it from the newly pulled state/:
   .venv\Scripts\python.exe engine\build_quant_command_center.py
   Copy-Item outputs\quant_command_center.html docs\index.html -Force
   git add docs\index.html
   $env:GIT_EDITOR = "true"; git rebase --continue
   git tag -f <ver>
   git push origin main --tags
   ```

8. **Verify live deployment**
   Check that `https://macro-quant-terminal.vercel.app/` serves the new `<span class="ver-tag"><ver></span>` badge.
