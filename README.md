# Leadership job matcher

The main branch runs every six hours and on manual dispatch. The portfolio reads docs/data/jobs.json from main. Edit config/profile.yaml to adjust keywords, salary or sources. The raw feed stays local.

Run from the repository root with Python 3.13

    python -m pip install pyyaml feedparser requests beautifulsoup4
    python scripts/fetch_jobs.py
    python scripts/match_and_rank.py
    python -m http.server --directory docs

The matcher requires a leadership title, a relevant domain, DFW or explicit US remote location, two skill matches and a published salary range reaching the target. It uses the first detected dollar range, which may be location dependent. Verify pay, eligibility and deadlines with the employer. Citi detail pages are checked from Irving search results and curated URLs. Coverage depends on employer feeds and is incomplete. Scores sort by keyword overlap and role terms, not probability of hire.
