import json
import os
from datetime import datetime, timezone
import feedparser
import requests
import yaml

RAW_OUTPUT_PATH = "data/raw_jobs.json"
CONFIG_PATH = "config/profile.yaml"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, application/xml, text/xml, */*",
}


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def fetch_rss_jobs(feeds):
    jobs = []
    for feed in feeds:
        try:
            resp = requests.get(feed["url"], headers=HEADERS, timeout=20)
            resp.raise_for_status()
            parsed = feedparser.parse(resp.content)
            count = 0
            for entry in parsed.entries:
                jobs.append({
                    "source": feed["name"],
                    "title": entry.get("title", "").strip(),
                    "company": entry.get("author", "").strip() or "See Posting",
                    "location": "Remote",
                    "url": entry.get("link", "").strip(),
                    "summary": entry.get("summary", entry.get("description", "")).strip(),
                    "published_at": entry.get("published", datetime.now(timezone.utc).isoformat()),
                })
                count += 1
            print(f"[INFO] RSS {feed['name']}: fetched {count} entries")
        except Exception as exc:
            print(f"[WARN] RSS fetch failed for {feed['name']}: {exc}")
    return jobs


def fetch_api_jobs(apis):
    jobs = []
    for api in apis:
        try:
            resp = requests.get(api["url"], headers=HEADERS, timeout=20)
            resp.raise_for_status()
            payload = resp.json()
            count = 0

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
                    count += 1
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
                    count += 1
            print(f"[INFO] API {api['name']}: fetched {count} entries")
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

    print(f"[INFO] Total raw job postings saved: {len(all_jobs)} -> {RAW_OUTPUT_PATH}")


if __name__ == "__main__":
    main()