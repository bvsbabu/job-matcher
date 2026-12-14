import json
from concurrent.futures import ThreadPoolExecutor
import os
import re
from datetime import datetime, timezone
from urllib.parse import urljoin
import feedparser
import requests
import yaml
from bs4 import BeautifulSoup

RAW_OUTPUT_PATH = "data/raw_jobs.json"
CONFIG_PATH = "config/profile.yaml"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/html, application/xml, text/xml, */*",
    "Accept-Language": "en-US,en;q=0.9",
}


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def fetch_greenhouse_boards(boards):
    jobs = []
    for board in boards:
        token = board["token"]
        name = board["name"]
        url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"
        try:
            resp = requests.get(url, headers=HEADERS, timeout=20)
            resp.raise_for_status()
            data = resp.json()
            items = data.get("jobs", [])
            for item in items:
                loc = (item.get("location") or {}).get("name", "")
                jobs.append({
                    "source": f"Greenhouse ({name})",
                    "title": (item.get("title") or "").strip(),
                    "company": name,
                    "location": loc.strip(),
                    "url": (item.get("absolute_url") or "").strip(),
                    "summary": (item.get("content") or "").strip(),
                    "published_at": item.get("updated_at") or datetime.now(timezone.utc).isoformat(),
                })
            print(f"[INFO] Greenhouse ({name}): fetched {len(items)} entries")
        except Exception as exc:
            print(f"[WARN] Greenhouse ({name}) failed: {exc}")
    return jobs


def fetch_lever_boards(boards):
    jobs = []
    for board in boards:
        token = board["token"]
        name = board["name"]
        url = f"https://api.lever.co/v0/postings/{token}?mode=json"
        try:
            resp = requests.get(url, headers=HEADERS, timeout=20)
            resp.raise_for_status()
            items = resp.json()
            for item in items:
                cats = item.get("categories") or {}
                loc = cats.get("location") or cats.get("allLocations") or ""
                if isinstance(loc, list):
                    loc = ", ".join(loc)
                jobs.append({
                    "source": f"Lever ({name})",
                    "title": (item.get("text") or "").strip(),
                    "company": name,
                    "location": str(loc).strip(),
                    "url": (item.get("hostedUrl") or "").strip(),
                    "summary": (item.get("descriptionPlain") or item.get("description") or "").strip(),
                    "published_at": datetime.now(timezone.utc).isoformat(),
                })
            print(f"[INFO] Lever ({name}): fetched {len(items)} entries")
        except Exception as exc:
            print(f"[WARN] Lever ({name}) failed: {exc}")
    return jobs


def fetch_ashby_boards(boards):
    jobs = []
    for board in boards:
        token = board["token"]
        name = board["name"]
        url = f"https://api.ashbyhq.com/posting-api/job-board/{token}?includeCompensation=true"
        try:
            resp = requests.get(url, headers=HEADERS, timeout=20)
            resp.raise_for_status()
            items = resp.json().get("jobs", [])
            for item in items:
                loc = item.get("location") or ("Remote" if item.get("isRemote") else "")
                jobs.append({
                    "source": f"Ashby ({name})",
                    "title": (item.get("title") or "").strip(),
                    "company": name,
                    "location": str(loc).strip() + (" Remote" if item.get("isRemote") else ""),
                    "pay": (item.get("compensation") or {}).get("compensationTierSummary",""),
                    "url": (item.get("jobUrl") or "").strip(),
                    "summary": (item.get("descriptionHtml") or "").strip(),
                    "published_at": item.get("publishedAt") or datetime.now(timezone.utc).isoformat(),
                })
            print(f"[INFO] Ashby ({name}): fetched {len(items)} entries")
        except Exception as exc:
            print(f"[WARN] Ashby ({name}) failed: {exc}")
    return jobs


def fetch_career_portals(portals):
    jobs = []
    for portal in portals:
        name = portal["name"]
        base_url = portal.get("base_url", "")
        company_label = name.replace(" Careers", "").strip()
        seen_urls = set()
        count = 0

        for page_url in portal.get("search_urls", []):
            try:
                resp = requests.get(page_url, headers=HEADERS, timeout=25)
                resp.raise_for_status()
                html_text = resp.text

                # 1. Try extracting embedded Phenom phApp.ddo JSON (used by Freddie Mac & Toyota)
                m = re.search(r"phApp\.ddo\s*=\s*(\{.*?\});\s*</script>", html_text, flags=re.DOTALL)
                if m:
                    try:
                        ddo = json.loads(m.group(1))
                        refine = ddo.get("eagerLoadRefineSearch") or {}
                        data_jobs = (refine.get("data") or {}).get("jobs") or []
                        for item in data_jobs:
                            title = (item.get("title") or "").strip()
                            req_id = item.get("jobSeqNo") or item.get("jobId") or ""
                            slug = re.sub(r"[^a-zA-Z0-9]+", "-", title).strip("-")
                            job_url = item.get("applyUrl") or (f"{base_url}/us/en/job/{req_id}/{slug}" if req_id else page_url)
                            if job_url in seen_urls or not title:
                                continue
                            seen_urls.add(job_url)
                            loc = item.get("location") or item.get("cityStateCountry") or ""
                            jobs.append({
                                "source": name,
                                "title": title,
                                "company": company_label,
                                "location": str(loc).strip(),
                                "url": job_url,
                                "summary": (item.get("descriptionTeaser") or title).strip(),
                                "published_at": item.get("postedDate") or datetime.now(timezone.utc).isoformat(),
                            })
                            count += 1
                    except Exception:
                        pass

                # 2. Fallback HTML anchor extraction for career pages (Citi, Phenom SSR cards)
                soup = BeautifulSoup(html_text, "html.parser")
                for a in soup.find_all("a", href=True):
                    href = a["href"].strip()
                    if "/job/" not in href:
                        continue
                    full_url = urljoin(base_url, href)
                    if full_url in seen_urls:
                        continue
                    title_txt = " ".join(a.get_text(" ", strip=True).split())
                    if len(title_txt) < 6 or title_txt.lower() in {"apply now", "view job", "learn more"}:
                        continue
                    seen_urls.add(full_url)
                    parent_txt = " ".join(a.parent.get_text(" ", strip=True).split()) if a.parent else title_txt
                    jobs.append({
                        "source": name,
                        "title": title_txt,
                        "company": company_label,
                        "location": parent_txt[:120],
                        "url": full_url,
                        "summary": parent_txt,
                        "published_at": datetime.now(timezone.utc).isoformat(),
                    })
                    count += 1
            except Exception as exc:
                print(f"[WARN] Portal {name} ({page_url}) failed: {exc}")

        print(f"[INFO] Portal {name}: fetched {count} unique postings")
    return jobs


def fetch_rss_jobs(feeds):
    jobs = []
    for feed in feeds:
        try:
            resp = requests.get(feed["url"], headers=HEADERS, timeout=20)
            resp.raise_for_status()
            parsed = feedparser.parse(resp.content)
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
            print(f"[INFO] RSS {feed['name']}: fetched {len(parsed.entries)} entries")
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
    with ThreadPoolExecutor(max_workers=6) as pool:
        tasks = [pool.submit(fn, [board]) for fn, key in [
            (fetch_greenhouse_boards, "greenhouse_boards"), (fetch_lever_boards, "lever_boards"),
            (fetch_ashby_boards, "ashby_boards"), (fetch_career_portals, "career_portals"),
            (fetch_rss_jobs, "rss_feeds"), (fetch_api_jobs, "json_apis")]
            for board in cfg.get(key, [])]
        for task in tasks:
            all_jobs.extend(task.result())
    if not all_jobs:
        raise RuntimeError("All sources empty")
    with open(RAW_OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(all_jobs, f, indent=2)

    print(f"[INFO] Total raw job postings saved: {len(all_jobs)} -> {RAW_OUTPUT_PATH}")


if __name__ == "__main__":
    main()
