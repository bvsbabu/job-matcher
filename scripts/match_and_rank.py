import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import requests
import yaml
from bs4 import BeautifulSoup

DFW = r"\b(dallas|dfw|fort worth|plano|frisco|irving|richardson|addison|westlake tx|southlake|mckinney|carrollton|lewisville)\b"
ROLE = r"\b(manager|lead|director|head of)\b"
AREA = r"\b(platform|infrastructure|cloud|devops|devsecops|site reliability|sre|shared services?|vulnerability management|ci/cd|developer productivity)\b"
EXCLUDE = r"\b(product manager|marketing|sales|finance|policy|tax|program manager|education|payments|ranking|finhub|recruiting|account manager|analyst)\b"
MONEY = r"\$\s*(\d{3},?\d{3}|\d{3}[kK])(?:\.00)?"

def dollars(value):
    return int(value.lower().replace('k','000').replace(',',''))

def match(job, cfg):
    title = job['title'].lower()
    loc = job['location'].lower()
    if not re.search(ROLE,title) or not re.search(AREA,title) or re.search(EXCLUDE,title):
        return
    if re.search(DFW,loc):
        region = 'Dallas area'
    elif 'remote' in loc and re.search(r'\b(us|usa|united states|texas)\b',loc) and 'select locations' not in loc:
        region = 'US remote'
    else:
        return
    url = urlsplit(job['url'])
    if url.scheme != 'https' or not url.hostname:
        return
    body = html.unescape(BeautifulSoup(html.unescape(job['summary']), 'html.parser').get_text(' ',strip=True))
    text = ' '.join(((job.get('pay') or '')+' '+body).split())
    ranges = re.findall(MONEY+r'\s*(?:-|–|—|to)\s*'+MONEY,text)
    if not ranges:
        return
    low, high = map(dollars,ranges[0])
    if high < cfg['salary_target'] or low > high:
        return
    skills = [k for k in cfg['skills'] if re.search(r'\b'+re.escape(k)+r'\b',title+' '+text,re.I)]
    if len(skills)<2:
        return
    return {**{k:job[k] for k in ['title','company','url','source','location','published_at']},
            'region':region,'low':low,'high':high,'matched_keywords':skills,
            'score':min(100,40+5*len(skills)+10*bool(re.search('devops|infrastructure|platform engineering|shared service|cloud',title)))}

def irving(slug):
    url = 'https://jobs.citi.com/job/irving/'+slug
    response = requests.get(url, timeout=15)
    response.raise_for_status()
    soup = BeautifulSoup(response.content,'html.parser')
    info = json.loads(soup.select_one('script[type="application/ld+json"]').string)
    text = ' '.join(soup.stripped_strings)
    if not re.search(r'Primary Location:\s*Irving',text):
        return
    close = re.search(r'Anticipated Posting Close Date: (\w+ \d+, \d{4})',text)
    if close and datetime.strptime(close[1],'%b %d, %Y').date()<datetime.now(timezone.utc).date():
        return
    return dict(title=info['title'],company='Citi',url=url,source='Citi Careers',
                location='Irving, TX',summary=text,published_at=info['datePosted'])

def main():
    cfg = yaml.safe_load(Path('config/profile.yaml').read_text())
    raw = json.loads(Path('data/raw_jobs.json').read_text())
    slugs = set(cfg['citi_irving'])
    for j in raw:
        if j['url'].startswith('https://jobs.citi.com/job/irving/') and re.search(ROLE,j['title'],re.I):
            slugs.add(j['url'].split('/irving/')[1])
    for slug in sorted(slugs)[:25]:
        try:
            item = irving(slug)
            if item:
                raw.append(item)
        except (requests.RequestException,ValueError,AttributeError,KeyError) as error:
            print('Citi listing skipped:',slug,error)
    unique = {m['url']:m for j in raw if (m:=match(j,cfg))}
    jobs = sorted(unique.values(),key=lambda j:(j['low']>=cfg['salary_target'],j['score']),reverse=True)
    payload = dict(updated_at=datetime.now(timezone.utc).isoformat(),total_raw_fetched=len(raw),
                   total_matches=len(jobs),jobs=jobs)
    Path('docs/data/jobs.json').write_text(json.dumps(payload,indent=2))
    for j in jobs:
        print(j['title'],j['low'],j['high'],j['matched_keywords'])

if __name__=='__main__':
    main()
