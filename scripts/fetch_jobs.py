import json
import os
from datetime import datetime, timezone
import feedparser
import requests

RAW_OUTPUT_PATH = "data/raw_jobs.json"
CONFIG_PATH = "config/profile.yaml"


def load_config():
    import yaml
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def fetch_rss_jobs(feeds):
    jobs = []
    for feed in feeds:
        try:
            parsed = feedparser.parse(feed["url"])
            for entry in parsed.entries:
                jobs.append({
                    "source": feed["name"],
                    "title": entry.get("title", "").strip(),
                    "company": entry.get("author", "").strip() or "See Posting",
                    "location": "Remote",
                    "url": entry.get("link", "").strip(),
                    "summary": entry.get("summary", "").strip(),
                    "published_at": entry.get("published", datetime.now(timezone.utc).isoformat()),
                })
        except Exception as exc:
            print(f"[WARN] RSS fetch failed for {feed['name']}: {exc}")
    return jobs


def fetch_api_jobs(apis):
    jobs = []
    for api in apis:
        try:
            resp = requests.get(api["url"], timeout=20)
            resp.raise_for_status()
            payload = resp.json()

            if api["name"] == "Remotive":
                for item in payload.get("jobs", []):
                    jobs.append({
                        "source": "Remotive",
                        "title": item.get("title", "").strip(),
                        "company": item.get("company_name", "").strip(),
                        "location": item.get("candidate_required_location", "Remote").strip(),
                        "url": item.get("url", "").strip(),
                        "summary": item.get("description", "").strip(),
                        "published_at": item.get("publication_date", datetime.now(timezone.utc).isoformat()),
                    })
            elif api["name"] == "Arbeitnow":
                for item in payload.get("data", []):
                    loc = "Remote" if item.get("remote") else item.get("location", "")
                    jobs.append({
                        "source": "Arbeitnow",
                        "title": item.get("title", "").strip(),
                        "company": item.get("company_name", "").strip(),
                        "location": str(loc).strip(),
                        "url": item.get("url", "").strip(),
                        "summary": item.get("description", "").strip(),
                        "published_at": item.get("created_at", datetime.now(timezone.utc).isoformat()),
                    })
        except Exception as exc:
            print(f"[WARN] API fetch failed for {api['name']}: {exc}")
    return jobs


def main():
    os.makedirs(os.path.dirname(RAW_OUTPUT_PATH), exist_ok=True)
    cfg = load_config()
    all_jobs = []
    all_jobs.extend(fetch_rss_jobs(cfg.get("rss_feeds", [])))
    all_jobs.extend(fetch_api_jobs(cfg.get("json_apis", [])))

    with open(RAW_OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(all_jobs, f, indent=2)

    print(f"Fetched {len(all_jobs)} raw job postings -> {RAW_OUTPUT_PATH}")


if __name__ == "__main__":
    main()
