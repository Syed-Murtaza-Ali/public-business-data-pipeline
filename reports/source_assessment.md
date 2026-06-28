# Task 1 — Data-Source Discovery & Assessment

**Target dataset:** Marketing agencies in **Chicago, Illinois, United States**.

Seven public sources were evaluated. Findings below come from live probes:
fetching each URL and `robots.txt` with a real browser User-Agent to check
whether listing pages are server-rendered with extractable fields.

| # | Source | URL | Info available | Approx. records (Chicago) | Permits automated access? | Expected quality | Difficulty | Limitations / risks | Selected? | Reason |
|---|--------|-----|----------------|--------------------------|----------------------------|------------------|------------|---------------------|-----------|--------|
| 1 | **OpenStreetMap (Overpass API)** | https://overpass-api.de/api/interpreter | Name, phone, website, email, address, lat/lon for `office=advertising_agency` / `office=marketing` | ~13 in Chicago bbox | **Yes** — public open API, automation is its purpose | Medium-High (structured tags, completeness varies) | Low | Coverage sparse for marketing agencies vs. software companies; addr:city sometimes empty | **Yes** | Open API, structured, richest field set (web+phone+email), no ToS conflict |
| 2 | **Expertise.com** | https://www.expertise.com/il/chicago/digital-marketing-agencies | Name, phone, website, address, city, state, postal code per listing (via embedded JSON-LD) | ~100s | **Yes** — listing paths are permitted | High (phone-rich structured JSON-LD, clean address) | Low | Some listings might be broadly classified | **Yes** | Robots-permitted, structured JSON-LD extraction, excellent phone + address + web coverage |
| 3 | **Yelp Fusion API** | https://api.yelp.com/v3/businesses/search | Name, rating, phone, address, categories | 240+ | Requires free API key | High (verified businesses, phone + address + URL) | Low-Medium | Rate-limited (500 calls/day free); requires API key registration | No | Would be excellent but requires account/key; out of scope for zero-credential collection |
| 4 | **Yellow Pages (yellowpages.com)** | https://www.yellowpages.com/chicago-il/marketing-programs-services | Name, phone, address | 100s | **No** — returns **HTTP 403 / 522** to scripted clients (anti-bot via Cloudflare) | High | High (blocked) | Bypassing the 403 would violate "do not bypass technical controls" rule | No | Access-controlled; respecting the 403, excluded |
| 5 | **Manta.com** | https://www.manta.com/mb.../marketing_agencies/chicago/il | Name, phone, address, category | ~50s | **No** — returns HTTP 403 to automated clients | Medium | High (blocked) | Anti-bot protection in place | No | Access-controlled; excluded |
| 6 | **DesignRush** | https://www.designrush.com/agency/digital-marketing/il/chicago | Name, rating, location, website | ~100s | Unclear (Cloudflare-fronted, JS-heavy) | Medium | High | Requires JS rendering; contact data sparse without detail pages | No | Too much effort for marginal gain over selected sources |
| 7 | **Sortlist** | https://www.sortlist.com/marketing/chicago-us | Name, services, location | ~50s | Unclear (JS-heavy, login walls for contact) | Medium | High | Contact data gated behind login | No | Contact data not publicly accessible |

## Selection summary

**Selected: OpenStreetMap (Overpass API)** and **Expertise.com** —
two independent public sources, both collected by script, with complementary
strengths (OSM = website + email; Expertise = phone + website + address via JSON-LD). Both clearly
permit automated access. This satisfies "≥2 sources, ≥1 scripted" while staying
inside every ethical boundary in the brief.

**Important note on Yellow Pages:** The original scraper used `yellowpages.com` 
(and before that, an incorrect domain). However, Cloudflare on yellowpages.com aggressively blocked the scraper with HTTP 403 and 522 errors, making it unsuitable for a standalone pipeline script. It was replaced with Expertise.com.

**Rejected on ethics/access controls, not convenience:** Clutch returns 403 to automated clients
— that is a technical access control, so it was excluded rather than bypassed.
Manta.com similarly returns 403.

## Responsible-collection measures applied
- Identifying `User-Agent` with a contact address on every request.
- 1.5 s minimum delay between requests; bounded retry with backoff on 429/5xx.
- Only robots-permitted paths fetched.
- No logins, CAPTCHAs, paywalls, or rate limits bypassed.
- Raw responses saved unmodified under `data/raw/`.
- Pagination capped at `MAX_PAGES = 4` per category to avoid excessive load.
