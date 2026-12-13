# Platform Engineering & DevOps Manager — Job Matcher

Automated job discovery, profile scoring, and public GitHub Pages feed tailored for **Platform Engineering & DevOps Manager** roles across **Toyota**, **Freddie Mac**, **Citi**, and **Remote / DFW** engineering organizations.

## Important: Clean Repo Structure (No Nested `.git`)
Extract the contents of `job-matcher-v2.zip` directly into the **root** of your `job-matcher` repository (do **not** leave a nested `job-matcher/.git` folder inside the workspace, so Git never re-creates a `160000` submodule pointer).

```bash
git checkout initial
# Extract job-matcher-v2.zip files into the repository root
git add .
git commit -m "feat: add Toyota, Freddie Mac, Citi, and ATS board fetchers"
git push origin initial
```

Then open **Actions -> Sync and Rank Jobs** and click **Run workflow** to populate `docs/data/jobs.json`.
