import json
import logging
from bs4 import BeautifulSoup
from .base import PoliteSession

log = logging.getLogger("collector.expertise")

SOURCE_NAME = "Expertise.com"

URLS = [
    "https://www.expertise.com/il/chicago/digital-marketing-agencies",
    "https://www.expertise.com/il/chicago/advertising-agencies",
    "https://www.expertise.com/il/chicago/public-relations",
    "https://www.expertise.com/il/chicago/seo-agencies",
    "https://www.expertise.com/il/chicago/social-media-marketing",
    "https://www.expertise.com/il/chicago/marketing-consultants",
    "https://www.expertise.com/il/chicago/branding-agencies",
    "https://www.expertise.com/il/chicago/web-design"
]

def collect(cfg, output_path):
    user_agent = cfg.get("user_agent", "Mozilla/5.0")
    sess = PoliteSession(user_agent, delay=1.0, retries=2)
    records = []

    for url in URLS:
        r = sess.get(url)
        if not r:
            log.warning("expertise: skip %s (failed to fetch)", url)
            continue
            
        soup = BeautifulSoup(r.text, 'lxml')
        
        for script in soup.find_all('script', type='application/ld+json'):
            try:
                data = json.loads(script.string)
                if isinstance(data, list):
                    for item in data:
                        if item.get('@type') == 'LocalBusiness':
                            records.append(_parse(item, url))
                elif isinstance(data, dict) and data.get('@type') == 'LocalBusiness':
                    records.append(_parse(data, url))
            except Exception as e:
                log.debug("expertise: error parsing json-ld %s", e)
                
    log.info("expertise: collected %d records", len(records))
    
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
        
    return records

def _parse(item, url):
    rec = {
        "business_name": item.get("name", ""),
        "business_category": "Marketing agencies",
        "website": item.get("url", ""),
        "phone": item.get("telephone", ""),
        "source_name": SOURCE_NAME,
        "source_url": url,
        "raw": item
    }
    
    addr = item.get("address", {})
    if isinstance(addr, dict):
        rec["city"] = addr.get("addressLocality", "")
        rec["state_region"] = addr.get("addressRegion", "")
        rec["country"] = addr.get("addressCountry", "")
        rec["postal_code"] = addr.get("postalCode", "")
        
    return rec
