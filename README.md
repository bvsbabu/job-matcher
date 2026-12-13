# Platform Engineering & DevOps Manager — Job Matcher

Automated job discovery, profile scoring, and public GitHub Pages feed tailored for **Platform Engineering & DevOps Manager** roles (AWS, Terraform, CI/CD, GitLab, containers, FinOps, and AI-enabled engineering workflows).

## Setup & Push to `initial` Branch

```bash
git clone https://github.com/bvsbabu/job-matcher.git
cd job-matcher
git checkout -b initial || git checkout initial
# Copy the starter files into the repository root
git add .
git commit -m "feat: add automated job fetcher, scorer, and GitHub Pages feed"
git push -u origin initial
```

Then in GitHub:
1. Go to **Settings -> Pages** and set the source branch to `initial` with folder `/docs`.
2. Go to **Actions -> Sync and Rank Jobs** and click **Run workflow** to populate `docs/data/jobs.json`.
