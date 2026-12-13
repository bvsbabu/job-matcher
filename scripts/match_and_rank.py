import hashlib
import json
import os
import re
from datetime import datetime, timezone
import yaml

RAW_INPUT_PATH = "data/raw_jobs.json"
OUTPUT_JSON_PATH = "docs/data/jobs.json"
CONFIG_PATH = "config/profile.yaml"


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def clean_html(text):
    return re.sub(r"<[^>]+>", " ", text or " ").lower()


def job_fingerprint(job):
    key = f"{job.get('title', '').lower().strip()}|{job.get('company', '').lower().strip()}|{job.get('url', '').lower().strip()}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]


def score_job(job, cfg):
    title = (job.get("title") or "").lower()
    location = (job.get("location") or "").lower()
    body = clean_html(job.get("summary"))
    combined = f"{title} {location} {body}"

    for excl in cfg.get("exclude_title_keywords", []):
        if excl.lower() in title:
            return 0, []

    score = 0
    matched_terms = []

    # 1. Role & management alignment (up to 35 pts)
    for role in cfg.get("target_roles", []):
        if role.lower() in title:
            score += 35
            matched_terms.append(f"Role: {role}")
            break
    else:
        if any(k in title for k in ["manager", "lead", "director", "head"]):
            score += 15
            matched_terms.append("Leadership title")

    # 2. Must-have stack check (up to 25 pts)
    must_hits = [k for k in cfg.get("must_have_any", []) if re.search(r"" + re.escape(k.lower()) + r"", combined)]
    if must_hits:
        score += min(25, len(must_hits) * 8)
        matched_terms.extend(must_hits[:4])

    # 3. Bonus keywords including AI, DevEx, FinOps (up to 25 pts)
    bonus_hits = [k for k in cfg.get("bonus_keywords", []) if re.search(r"" + re.escape(k.lower()) + r"", combined)]
    if bonus_hits:
        score += min(25, len(bonus_hits) * 5)
        matched_terms.extend([f"+{k}" for k in bonus_hits[:5]])

    # 4. Preferred location / remote (up to 15 pts)
    for loc in cfg.get("preferred_locations", []):
        if loc.lower() in location or loc.lower() in combined:
            score += 15
            matched_terms.append(f"Loc: {loc}")
            break

    return min(100, score), matched_terms


def main():
    if not os.path.exists(RAW_INPUT_PATH):
        print("No raw_jobs.json found; skipping.")
        return

    cfg = load_config()
    with open(RAW_INPUT_PATH, "r", encoding="utf-8") as f:
        raw_jobs = json.load(f)

    seen = set()
    ranked = []

    for job in raw_jobs:
        fp = job_fingerprint(job)
        if fp in seen:
            continue
        seen.add(fp)

        score, reasons = score_job(job, cfg)
        if score >= cfg.get("min_score", 40):
            ranked.append({
                "id": fp,
                "title": job.get("title"),
                "company": job.get("company"),
                "location": job.get("location"),
                "source": job.get("source"),
                "url": job.get("url"),
                "published_at": job.get("published_at"),
                "score": score,
                "matched_keywords": reasons,
            })

    ranked.sort(key=lambda x: x["score"], reverse=True)
    ranked = ranked[: cfg.get("max_jobs_published", 100)]

    os.makedirs(os.path.dirname(OUTPUT_JSON_PATH), exist_ok=True)
    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "total_matches": len(ranked),
        "jobs": ranked,
    }

    with open(OUTPUT_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    print(f"Published {len(ranked)} matched jobs -> {OUTPUT_JSON_PATH}")


if __name__ == "__main__":
    main()
