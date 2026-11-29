# Contributing to EduPredict

Thanks for helping. This project handles information about students, so a few rules matter more than usual.

## Ground rules

1. **No real student data in the repository.** That includes real marksheets, reports, screenshots and test files. Use only the fake PDFs from `python tests/pdf_samples.py` and invented values. `.gitignore` blocks `*.pdf` (except in `docs/`), but check `git status` before every commit.
2. **No secrets.** Never commit passwords, tokens or `.env` files.
3. **Keep the model honest.** Do not make predictions from missing or guessed values, and do not type model results into the code or the README by hand: they come from `models/model_metadata.json`.
4. **`main` must always work.** The app must start and the tests must pass.

## Set up

```powershell
git clone https://github.com/adithyant24cs-hue/EduPredict-Student-performance-analyser.git
cd EduPredict-Student-performance-analyser
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
python tests/test_phase14_integration.py
```

## Workflow: one branch per change

```powershell
git checkout main
git pull origin main
git checkout -b feature/short-description    # or fix/short-description
# ...make your change, run the tests...
git add <files you changed>
git commit -m "feat: add attendance warning to the report"
git push -u origin feature/short-description
```

Then open a **Pull Request** on GitHub into `main`. Another team member reviews it, and the branch is merged once the tests pass. Delete the branch after merging.

## Commit messages

Start with a type, then say what changed in plain words:

| Type | Use for | Example |
|---|---|---|
| `feat:` | a new feature | `feat: add study plan to recommendations` |
| `fix:` | a bug fix | `fix: label semester rows on multi-page PDFs` |
| `test:` | tests | `test: add scanned PDF case` |
| `docs:` | README, test plan, comments | `docs: add screenshots to README` |
| `chore:` | housekeeping | `chore: update requirements.txt` |

Make small commits that each do one thing.

## Before you open a Pull Request

- [ ] `python tests/test_phase14_integration.py` shows 0 failed
- [ ] The test file for the part you changed passes
- [ ] `streamlit run app/app.py` starts and the page you changed works
- [ ] `git status` shows no PDFs, no `venv/`, and no personal data
- [ ] New behaviour has a test, or a new case in `docs/TEST_PLAN.md`

## Conflicts

If `git pull` reports a conflict, do not guess. Open the file, keep the correct lines, remove the `<<<<<<<`, `=======` and `>>>>>>>` markers, then `git add` the file and `git commit`. Ask the team if unsure. Never use `git push --force` on `main`.
