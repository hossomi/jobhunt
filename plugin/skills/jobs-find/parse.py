"""Parse saved job source responses (ATS and aggregator APIs) into common job records.

Usage: parse.py <format> <response file>... --out <dir> [--prefix <name>] [--url <request url>]

Prints a JSON array of records: title, url, company, location, remote, posted, text_file.
Posting texts (plain text) are written to <out>/<prefix>-<n>.txt. No network access.
"""

import argparse
import email.utils
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

RECORD_FIELDS = ["title", "url", "company", "location", "remote", "posted"]


# ==================================================
# Value helpers
# ==================================================

def get(obj, path):
    """Value at a dotted path (e.g. "location.name"), or None."""
    for key in path.split("."):
        if not isinstance(obj, dict):
            return None
        obj = obj.get(key)
    return obj


def first(obj, *paths):
    """First non-empty value among the paths."""
    for path in paths:
        value = get(obj, path)
        if value not in (None, "", [], {}):
            return value
    return None


class _TextParser(HTMLParser):
    BLOCKS = {"p", "div", "br", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article"}

    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        elif tag == "li":
            self.parts.append("\n- ")
        elif tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        elif tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def to_text(value):
    """Plain text from HTML (also HTML-escaped HTML) or plain text."""
    if not value:
        return None
    value = str(value)
    if "&lt;" in value and "<" not in value:
        value = html.unescape(value)
    parser = _TextParser()
    parser.feed(value)
    parser.close()
    lines = [re.sub(r"[ \t\xa0]+", " ", line).strip() for line in "".join(parser.parts).splitlines()]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return text or None


def to_date(value, today=None):
    """YYYY-MM-DD from ISO dates, epoch seconds/milliseconds, RFC 822 dates or relative Workday dates."""
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        seconds = value / 1000 if value > 1e11 else value
        return datetime.fromtimestamp(seconds, timezone.utc).date().isoformat()
    value = str(value).strip()
    if re.fullmatch(r"\d+", value):
        return to_date(int(value))
    if re.match(r"\d{4}-\d{2}-\d{2}", value):
        return value[:10]
    today = today or date.today()
    lower = value.lower()
    if "today" in lower:
        return today.isoformat()
    if "yesterday" in lower:
        return (today - timedelta(days=1)).isoformat()
    match = re.search(r"(\d+)(\+?) days? ago", lower)
    if match:
        # "30+ days ago" is only a bound, not a date.
        return None if match.group(2) else (today - timedelta(days=int(match.group(1)))).isoformat()
    try:
        return email.utils.parsedate_to_datetime(value).date().isoformat()
    except (TypeError, ValueError):
        return None


def to_remote(value):
    """True for fully remote, False for hybrid/on-site, None if unknown."""
    if isinstance(value, bool):
        return value
    if not value:
        return None
    lower = str(value).lower()
    if any(word in lower for word in ("hybrid", "on-site", "onsite", "on site", "office", "none")):
        return False
    if any(word in lower for word in ("remote", "fully", "telecommut", "anywhere")):
        return True
    return None


def to_location(value):
    """Location text from a string, a dict (name, label, city, region, country) or a list of them."""
    if not value:
        return None
    if isinstance(value, str):
        return value.strip() or None
    if isinstance(value, list):
        parts = [to_location(v) for v in value]
        return "; ".join(dict.fromkeys(p for p in parts if p)) or None
    if isinstance(value, dict):
        named = first(value, "name", "label", "fullLocation", "location", "locationName")
        if isinstance(named, str):
            return named.strip() or None
        parts = [first(value, key) for key in ("city", "region", "state", "country", "countryName")]
        return ", ".join(str(p) for p in parts if p and isinstance(p, str)) or None
    return str(value)


def join_text(*parts):
    return "\n\n".join(p.strip() for p in parts if p and p.strip()) or None


def join_location(*parts):
    return ", ".join(str(p) for p in parts if p) or None


def items_at(data, *paths):
    """The list of postings: the data itself if a list, else the first list at the paths."""
    if isinstance(data, list):
        return data
    for path in paths:
        value = get(data, path)
        if isinstance(value, list):
            return value
    return []


def origin(url):
    parts = urlsplit(url or "")
    return f"{parts.scheme}://{parts.netloc}" if parts.netloc else ""


# ==================================================
# Parsers: (raw response text, request url) -> list of records with "text"
# ==================================================

def parse_greenhouse(raw, url):
    # Also Gem, which has the same shape.
    records = []
    for job in items_at(json.loads(raw), "jobs", "job_posts", "data"):
        records.append({
            "title": first(job, "title"),
            "url": first(job, "absolute_url", "job_post_url", "url"),
            "location": to_location(first(job, "location")),
            "remote": None,
            "posted": to_date(first(job, "first_published", "first_published_at", "created_at", "updated_at")),
            "text": to_text(first(job, "content", "description")),
        })
    return records


def parse_lever(raw, url):
    records = []
    for job in items_at(json.loads(raw), "data"):
        sections = [first(job, "descriptionPlain") or to_text(first(job, "description"))]
        for item in job.get("lists") or []:
            sections.append(join_text(item.get("text"), to_text(item.get("content"))))
        sections.append(first(job, "additionalPlain") or to_text(first(job, "additional")))
        records.append({
            "title": first(job, "text"),
            "url": first(job, "hostedUrl"),
            "location": first(job, "categories.location") or to_location(first(job, "categories.allLocations")),
            "remote": to_remote(first(job, "workplaceType")),
            "posted": to_date(first(job, "createdAt")),
            "text": join_text(*sections),
        })
    return records


def parse_ashby(raw, url):
    records = []
    for job in items_at(json.loads(raw), "jobs"):
        if job.get("isListed") is False:
            continue
        remote = job.get("isRemote")
        records.append({
            "title": first(job, "title"),
            "url": first(job, "jobUrl", "applyUrl"),
            "location": to_location([first(job, "location")] + [first(s, "location") for s in job.get("secondaryLocations") or []]),
            "remote": to_remote(first(job, "workplaceType")) if remote is None else remote,
            "posted": to_date(first(job, "publishedAt", "updatedAt")),
            "text": first(job, "descriptionPlain") or to_text(first(job, "descriptionHtml")),
        })
    return records


def parse_workable(raw, url):
    records = []
    for job in items_at(json.loads(raw), "jobs", "results"):
        records.append({
            "title": first(job, "title"),
            "url": first(job, "url", "shortlink", "application_url"),
            "location": join_location(first(job, "city"), first(job, "state"), first(job, "country")) or to_location(first(job, "location")),
            "remote": to_remote(first(job, "telecommuting", "workplace", "remote")),
            "posted": to_date(first(job, "published_on", "created_at", "published")),
            "text": join_text(to_text(first(job, "description")), to_text(first(job, "requirements")), to_text(first(job, "benefits"))),
        })
    return records


def parse_smartrecruiters(raw, url):
    records = []
    for job in items_at(json.loads(raw), "content"):
        company = first(job, "company.identifier")
        job_id = first(job, "id")
        records.append({
            "title": first(job, "name"),
            "url": f"https://jobs.smartrecruiters.com/{company}/{job_id}" if company and job_id else first(job, "ref"),
            "company": first(job, "company.name"),
            "location": to_location(first(job, "location.fullLocation")) or to_location(first(job, "location")),
            "remote": to_remote(first(job, "location.remote")),
            "posted": to_date(first(job, "releasedDate", "createdOn")),
            "text": None,
        })
    return records


def parse_recruitee(raw, url):
    records = []
    for job in items_at(json.loads(raw), "offers"):
        records.append({
            "title": first(job, "title"),
            "url": first(job, "careers_url", "url"),
            "location": first(job, "location") or join_location(first(job, "city"), first(job, "country")),
            "remote": to_remote(first(job, "remote")),
            "posted": to_date(first(job, "published_at", "created_at")),
            "text": join_text(to_text(first(job, "description")), to_text(first(job, "requirements"))),
        })
    return records


def local(tag):
    return tag.rsplit("}", 1)[-1]


def children(element, name):
    return [child for child in element if local(child.tag) == name]


def child_text(element, name):
    for child in element:
        if local(child.tag) == name:
            return (child.text or "").strip() or None
    return None


def parse_personio(raw, url):
    records = []
    for position in ET.fromstring(raw).iter():
        if local(position.tag) != "position":
            continue
        job_id = child_text(position, "id")
        sections = []
        for descriptions in children(position, "jobDescriptions"):
            for description in children(descriptions, "jobDescription"):
                sections.append(join_text(child_text(description, "name"), to_text(child_text(description, "value"))))
        offices = [child_text(position, "office")] + [o.text for a in children(position, "additionalOffices") for o in a]
        records.append({
            "title": child_text(position, "name"),
            "url": f"{origin(url)}/job/{job_id}" if job_id else None,
            "location": "; ".join(o for o in offices if o) or None,
            "remote": None,
            "posted": to_date(child_text(position, "createdAt")),
            "text": join_text(*sections),
        })
    return records


def parse_teamtailor(raw, url):
    records = []
    for item in ET.fromstring(raw).iter():
        if local(item.tag) != "item":
            continue
        locations = []
        for element in item.iter():
            if local(element.tag) == "location":
                locations.append(join_location(child_text(element, "city"), child_text(element, "country")) or (element.text or "").strip())
        records.append({
            "title": child_text(item, "title"),
            "url": child_text(item, "link"),
            "location": "; ".join(l for l in locations if l) or None,
            "remote": to_remote(child_text(item, "remoteStatus")),
            "posted": to_date(child_text(item, "pubDate")),
            "text": to_text(child_text(item, "description")),
        })
    return records


def parse_pinpoint(raw, url):
    records = []
    for job in items_at(json.loads(raw), "data"):
        records.append({
            "title": first(job, "title"),
            "url": first(job, "url"),
            "location": to_location(first(job, "location")),
            "remote": to_remote(first(job, "workplace_type")),
            "posted": None,
            "text": join_text(to_text(first(job, "description")), to_text(first(job, "key_responsibilities")), to_text(first(job, "skills_knowledge_expertise"))),
        })
    return records


def parse_polymer(raw, url):
    records = []
    for job in items_at(json.loads(raw), "items", "jobs", "data"):
        records.append({
            "title": first(job, "title"),
            "url": first(job, "job_post_url", "url"),
            "location": to_location(first(job, "location", "display_location", "city")),
            "remote": to_remote(first(job, "remoteness_pretty", "remoteness", "kind_pretty")),
            "posted": to_date(first(job, "published_at", "created_at")),
            "text": to_text(first(job, "description", "job_description")),
        })
    return records


def parse_breezy(raw, url):
    records = []
    for job in items_at(json.loads(raw), "positions"):
        records.append({
            "title": first(job, "name"),
            "url": first(job, "url"),
            "location": to_location(first(job, "location")),
            "remote": to_remote(first(job, "location.is_remote", "type.name")),
            "posted": to_date(first(job, "published_date", "creation_date")),
            "text": to_text(first(job, "description")),
        })
    return records


def parse_bamboohr(raw, url):
    records = []
    for job in items_at(json.loads(raw), "result"):
        job_id = first(job, "id")
        records.append({
            "title": first(job, "jobOpeningName", "title"),
            "url": f"{origin(url)}/careers/{job_id}" if job_id else None,
            "location": join_location(first(job, "location.city"), first(job, "location.state"), first(job, "location.country")),
            "remote": to_remote(first(job, "isRemote", "locationType")),
            "posted": to_date(first(job, "datePosted")),
            "text": None,
        })
    return records


def parse_rippling(raw, url):
    records = []
    for job in items_at(json.loads(raw), "items", "results", "jobs"):
        records.append({
            "title": first(job, "name", "title"),
            "url": first(job, "url"),
            "location": to_location(first(job, "workLocation", "locations", "location")),
            "remote": to_remote(to_location(first(job, "workLocation", "locations", "location"))),
            "posted": None,
            "text": None,
        })
    return records


def parse_manatal(raw, url):
    records = []
    for job in items_at(json.loads(raw), "results"):
        records.append({
            "title": first(job, "position_name", "title"),
            "url": first(job, "url", "job_url"),
            "location": first(job, "location_display") or join_location(first(job, "city"), first(job, "state"), first(job, "country")),
            "remote": to_remote(first(job, "is_remote", "workplace_type")),
            "posted": to_date(first(job, "created_at", "published_at")),
            "text": to_text(first(job, "description")),
        })
    return records


def parse_workday(raw, url):
    # Postings are public at https://<host>/<site><externalPath>; the request URL is .../wday/cxs/<tenant>/<site>/jobs.
    parts = urlsplit(url or "").path.strip("/").split("/")
    site = parts[3] if len(parts) >= 5 and parts[:2] == ["wday", "cxs"] else ""
    records = []
    for job in items_at(json.loads(raw), "jobPostings"):
        path = first(job, "externalPath")
        records.append({
            "title": first(job, "title"),
            "url": f"{origin(url)}/{site}{path}" if path and site else None,
            "location": first(job, "locationsText"),
            "remote": to_remote(first(job, "remoteType")),
            "posted": to_date(first(job, "postedOn")),
            "text": None,
        })
    return records


def parse_gupy(raw, url):
    records = []
    for job in items_at(json.loads(raw), "data"):
        workplace = first(job, "workplaceType")
        records.append({
            "title": first(job, "name"),
            "url": first(job, "jobUrl"),
            "company": first(job, "careerPageName", "companyName"),
            "location": join_location(first(job, "city"), first(job, "state"), first(job, "country")),
            "remote": to_remote(workplace) if workplace else to_remote(first(job, "isRemoteWork")),
            "posted": to_date(first(job, "publishedDate")),
            "text": to_text(first(job, "description")),
        })
    return records


def parse_himalayas(raw, url):
    records = []
    for job in items_at(json.loads(raw), "jobs", "data"):
        restrictions = first(job, "locationRestrictions")
        if isinstance(restrictions, list) and len(restrictions) >= 10:
            restrictions = None
        records.append({
            "title": first(job, "title"),
            "url": first(job, "applicationLink", "guid", "url"),
            "company": first(job, "companyName", "company.name"),
            "location": to_location(restrictions) or "Worldwide",
            "remote": True,
            "posted": to_date(first(job, "pubDate", "publishedAt", "createdAt")),
            "text": to_text(first(job, "description", "excerpt")),
        })
    return records


class _LinkedInParser(HTMLParser):
    """Job cards of a LinkedIn guest search page (`cards`), or the fields of a guest posting page (`page`)."""

    CARD_FIELDS = {"base-search-card__title": "title", "base-search-card__subtitle": "company", "job-search-card__location": "location"}
    PAGE_FIELDS = {"top-card-layout__title": "title", "topcard__org-name-link": "company", "topcard__flavor--bullet": "location"}
    VOID = {"br", "img", "hr", "input", "meta", "link"}

    def __init__(self):
        super().__init__()
        self.cards = []
        self.page = {}
        self.field = None
        self.depth = 0
        self.description = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = set((attrs.get("class") or "").split())
        if self.description is not None:
            self.description.append(self.get_starttag_text())
            if tag not in self.VOID:
                self.depth += 1
            return
        if classes & {"description__text", "show-more-less-html__markup"} and "description" not in self.page:
            self.description, self.depth = [], 1
            return
        urn = attrs.get("data-entity-urn") or ""
        if "jobPosting:" in urn:
            self.cards.append({"id": urn.rsplit(":", 1)[-1]})
        target = self.cards[-1] if self.cards else self.page
        if tag == "time" and attrs.get("datetime"):
            target["posted"] = attrs["datetime"]
        for css, name in (self.CARD_FIELDS | self.PAGE_FIELDS).items():
            if css in classes and name not in target:
                self.field = (target, name)

    def handle_endtag(self, tag):
        if self.description is not None:
            self.depth -= 1
            if self.depth <= 0:
                self.page["description"] = "".join(self.description)
                self.description = None
            else:
                self.description.append(f"</{tag}>")
            return
        self.field = None

    def handle_data(self, data):
        if self.description is not None:
            self.description.append(html.escape(data))
        elif self.field and data.strip():
            target, name = self.field
            target[name] = (target.get(name, "") + " " + data.strip()).strip()


def parse_linkedin(raw, url):
    """Search pages give cards without text; a posting page (--url) gives one record with its text."""
    parser = _LinkedInParser()
    parser.feed(raw)
    parser.close()
    records = []
    for card in parser.cards:
        job_id = card.get("id")
        records.append({
            "title": card.get("title"),
            "url": f"https://www.linkedin.com/jobs/view/{job_id}" if job_id else None,
            "company": card.get("company"),
            "location": card.get("location"),
            "remote": None,
            "posted": to_date(card.get("posted")),
            "text": None,
        })
    if not records and parser.page.get("description"):
        job_id = re.search(r"(\d{6,})", url or "")
        page = parser.page
        records.append({
            "title": page.get("title"),
            "url": f"https://www.linkedin.com/jobs/view/{job_id.group(1)}" if job_id else url,
            "company": page.get("company"),
            "location": page.get("location"),
            "remote": None,
            "posted": to_date(page.get("posted")),
            "text": to_text(page["description"]),
        })
    # An empty page (only a doctype and comments) means no more results; any other page without jobs is a block
    # (e.g. the anti-bot script LinkedIn sends with HTTP 429).
    empty = not re.sub(r"<!DOCTYPE[^>]*>|<!--.*?-->|\s", "", raw, flags=re.I | re.S)
    if not records and not empty and "jobPosting:" not in raw and "top-card-layout" not in raw:
        raise ValueError("no job cards or posting found (blocked or unexpected page)")
    return records


PARSERS = {
    "greenhouse": parse_greenhouse,
    "gem": parse_greenhouse,
    "lever": parse_lever,
    "ashby": parse_ashby,
    "workable": parse_workable,
    "smartrecruiters": parse_smartrecruiters,
    "recruitee": parse_recruitee,
    "personio": parse_personio,
    "teamtailor": parse_teamtailor,
    "pinpoint": parse_pinpoint,
    "polymer": parse_polymer,
    "breezy": parse_breezy,
    "bamboohr": parse_bamboohr,
    "rippling": parse_rippling,
    "manatal": parse_manatal,
    "workday": parse_workday,
    "gupy": parse_gupy,
    "himalayas": parse_himalayas,
    "linkedin": parse_linkedin,
}


# ==================================================
# Main
# ==================================================

def parse_files(fmt, paths, url=None):
    records = []
    for path in paths:
        try:
            records += PARSERS[fmt](Path(path).read_text(encoding="utf-8"), url)
        except (ValueError, ET.ParseError) as e:
            raise ValueError(f"{path}: {e}") from e
    # Same posting on several pages: keep the first.
    seen, unique = set(), []
    for record in records:
        key = record.get("url") or id(record)
        if key not in seen:
            seen.add(key)
            unique.append({field: record.get(field) for field in RECORD_FIELDS} | {"text": record.get("text")})
    return unique


def write_records(records, out_dir, prefix):
    out_dir.mkdir(parents=True, exist_ok=True)
    result = []
    for n, record in enumerate(records, start=1):
        text_file = None
        if record["text"]:
            text_file = out_dir / f"{prefix}-{n}.txt"
            text_file.write_text(record["text"] + "\n", encoding="utf-8")
        result.append({f: record[f] for f in RECORD_FIELDS} | {"text_file": str(text_file) if text_file else None})
    return result


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Parse saved job source responses into job records.")
    parser.add_argument("format", help="Source format: " + ", ".join(PARSERS))
    parser.add_argument("files", nargs="+", help="Saved response files (pages of the same source).")
    parser.add_argument("--out", required=True, help="Directory for the posting texts.")
    parser.add_argument("--prefix", help="Text file name prefix, unique per source. Default: the format.")
    parser.add_argument("--url", help="Request URL, to build posting URLs for sources that only return ids.")
    args = parser.parse_args()

    if args.format not in PARSERS:
        sys.exit(f"Unknown format: {args.format}. Known: {', '.join(PARSERS)}")
    try:
        records = parse_files(args.format, args.files, args.url)
    except (ValueError, ET.ParseError) as e:
        sys.exit(f"Invalid {args.format} response: {e}")
    print(json.dumps(write_records(records, Path(args.out), args.prefix or args.format), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
