import hashlib
import html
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


def clean_text(text):
    unescaped = html.unescape(text or "")
    no_tags = re.sub(r"<[^>]+>", " ", unescaped)
    return re.sub(r"\s+", " ", no_tags).strip().lower()


def contains_keyword(keyword, text):
    kw = re.escape(keyword.lower().strip())
    if not kw:
        return False
    pattern = r"(?<![a-z0-9_+.-])" + kw + r"(?![a-z0-9_+.-])"
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def job_fingerprint(job):
    key = f"{job.get('title', '').lower().strip()}|{job.get('company', '').lower().strip()}|{job.get('url', '').lower().strip()}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]


def score_job(job, cfg):
    title = clean_text(job.get("title"))
    company = clean_text(job.get("company"))
    location = clean_text(job.get("location"))
    body = clean_text(job.get("summary"))
    combined = f"{title} {company} {location} {body}"

    for excl in cfg.get("exclude_title_keywords", []):
        if contains_keyword(excl, title):
            return 0, []

    score = 0
    matched_terms = []

    # 1. Priority company boost (up to 25 pts)
    for comp in cfg.get("priority_companies", []):
        if contains_keyword(comp, company) or contains_keyword(comp, title):
            score += 25
            matched_terms.append(f"Target Co: {comp.title()}")
            break

    # 2. Role & management/lead alignment (up to 35 pts)
    for role in cfg.get("target_roles", []):
        if contains_keyword(role, title):
            score += 35
            matched_terms.append(f"Role: {role}")
            break
    else:
        if any(contains_keyword(k, title) for k in ["manager", "mgr", "lead", "director", "head", "principal", "vp"]):
            score += 20
            matched_terms.append("Leadership title")

    # 3. Core cloud / DevOps / platform stack check (up to 20 pts)
    must_hits = [k for k in cfg.get("must_have_any", []) if contains_keyword(k, combined)]
    if must_hits:
        score += min(20, len(must_hits) * 7)
        matched_terms.extend(must_hits[:4])

    # 4. Bonus keywords including AI, DevEx, FinOps (up to 15 pts)
    bonus_hits = [k for k in cfg.get("bonus_keywords", []) if contains_keyword(k, combined)]
    if bonus_hits:
        score += min(15, len(bonus_hits) * 5)
        matched_terms.extend([f"+{k}" for k in bonus_hits[:4]])

    # 5. Preferred location / remote (up to 15 pts)
    for loc in cfg.get("preferred_locations", []):
        if contains_keyword(loc, location) or contains_keyword(loc, title):
            score += 15
            matched_terms.append(f"Loc: {loc}")
            break

    return min(100, score), matched_terms


def main():
    if not os.path.exists(RAW_INPUT_PATH):
        print("[WARN] No raw_jobs.json found; skipping.")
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
        if score >= cfg.get("min_score", 25):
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
    ranked = ranked[: cfg.get("max_jobs_published", 150)]

    os.makedirs(os.path.dirname(OUTPUT_JSON_PATH), exist_ok=True)
    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "total_raw_fetched": len(raw_jobs),
        "total_matches": len(ranked),
        "jobs": ranked,
    }

    with open(OUTPUT_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    print(f"[INFO] Evaluated {len(raw_jobs)} raw jobs -> published {len(ranked)} matches to {OUTPUT_JSON_PATH}")


if __name__ == "__main__":
    main()
