from concurrent.futures import ThreadPoolExecutor, as_completed
import io
import json
from pathlib import Path
import re
import time
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

BASE_URL = "https://www.jcboseust.ac.in/"
ALLOWED_DOMAINS = (
    "www.jcboseust.ac.in",
    "jcboseust.ac.in",
    "jcboseustadm.samarth.edu.in",
)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) CampusQueryAI/1.0"
}

CACHE_FILE = Path(__file__).resolve().parents[1] / ".web_cache.json"
CACHE_TTL_SECONDS = 1800

_PAGE_CACHE: dict[str, tuple[float, str]] = {}
_PDF_CACHE: dict[str, tuple[float, str]] = {}

if CACHE_FILE.exists():
    try:
        _raw = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        _PAGE_CACHE = {k: (v[0], v[1]) for k, v in _raw.get("pages", {}).items()}
        _PDF_CACHE = {k: (v[0], v[1]) for k, v in _raw.get("pdfs", {}).items()}
    except Exception:
        pass


def _save_cache():
    try:
        CACHE_FILE.write_text(
            json.dumps({"pages": _PAGE_CACHE, "pdfs": _PDF_CACHE}),
            encoding="utf-8",
        )
    except Exception:
        pass


SEED_URLS = [
    "https://www.jcboseust.ac.in/admissions",
    "https://www.jcboseust.ac.in/department-of-management-studies",
    "https://www.jcboseust.ac.in/department-of-computer-applications",
    "https://www.jcboseust.ac.in/department-of-computer-engineering",
    "https://www.jcboseust.ac.in/student-clubs",
    "https://www.jcboseust.ac.in/events",
    "https://www.jcboseust.ac.in/training-and-placement",
    "https://jcboseustadm.samarth.edu.in/index.php/site/index",
]

TOPIC_KEYWORDS = {
    "admission": ["admission", "admissions", "prospectus", "brochure", "eligibility", "aggregate", "percentage", "counselling", "apply", "mca", "btech", "mtech", "mba", "bba", "phd", "samarth", "jee", "hstes"],
    "course": ["course", "courses", "programme", "programmes", "department", "departments", "syllabus", "scheme", "faculty", "mca", "mba", "bba", "btech", "mtech", "msc", "bsc", "management", "computer", "engineering", "ug", "pg", "phd"],
    "notice": ["notice", "notices", "circular", "announcement", "notification", "datesheet", "exam", "result", "scholarship"],
    "placement": ["placement", "placements", "training", "tpo", "recruiter", "internship", "career", "package"],
    "facility": ["facility", "facilities", "hostel", "library", "lab", "sports", "campus", "infrastructure", "medical"],
    "event": ["event", "events", "hackathon", "workshop", "seminar", "conference", "fdp", "webinar", "fest", "culmyca", "club", "clubs", "society", "societies", "manan", "srijan", "ieee", "nss", "ncc", "cultural", "competition"],
    "admin": ["vicechancellor", "chancellor", "registrar", "administration", "about", "history", "contact", "naac", "nirf"],
}

PDF_TRIGGER_TERMS = {"percentage", "aggregate", "eligibility", "brochure", "prospectus", "fee", "fees", "datesheet", "syllabus", "criteria"}

DATE_PATTERN = re.compile(
    r"\b(?:\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{2,4})\b",
    re.IGNORECASE,
)


def _fetch_html(url: str, timeout: int = 5) -> str:
    now = time.time()
    cached = _PAGE_CACHE.get(url)
    if cached and (now - cached[0]) < CACHE_TTL_SECONDS:
        return cached[1]

    response = requests.get(url, headers=HEADERS, timeout=timeout)
    response.raise_for_status()
    _PAGE_CACHE[url] = (now, response.text)
    _save_cache()
    return response.text


def _extract_pdf_relevant_text(url: str, query_terms: set[str], max_pages: int = 35) -> str:
    now = time.time()
    cached = _PDF_CACHE.get(url)
    if cached and (now - cached[0]) < CACHE_TTL_SECONDS:
        full_pages = cached[1].split("\n---PAGE---\n")
    else:
        response = requests.get(url, headers=HEADERS, timeout=8)
        response.raise_for_status()
        reader = PdfReader(io.BytesIO(response.content))
        full_pages = []
        for page in reader.pages[:max_pages]:
            txt = page.extract_text() or ""
            full_pages.append(re.sub(r"\s+", " ", txt).strip())
        _PDF_CACHE[url] = (now, "\n---PAGE---\n".join(full_pages))
        _save_cache()

    scored_pages = []
    for idx, page_text in enumerate(full_pages, start=1):
        if not page_text:
            continue
        low = page_text.lower()
        score = sum(3 if term in low else 0 for term in query_terms)
        if "%" in low or "aggregate" in low or "eligibility" in low or "duration" in low:
            score += 4
        if score > 0:
            scored_pages.append((score, idx, page_text))

    scored_pages.sort(key=lambda item: item[0], reverse=True)
    return "\n".join(f"[Page {idx}] {txt[:1500]}" for _, idx, txt in scored_pages[:3])


def _is_official_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and parsed.netloc in ALLOWED_DOMAINS


def _clean_text(soup: BeautifulSoup) -> str:
    for tag in soup(["script", "style", "noscript", "nav", "footer"]):
        tag.decompose()
    text = soup.get_text(" ", strip=True)
    return re.sub(r"\s+", " ", text).strip()


def _extract_links(soup: BeautifulSoup, page_url: str):
    links = []
    seen = set()
    for anchor in soup.find_all("a", href=True):
        raw_href = anchor["href"].strip()
        if not raw_href or raw_href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        full_url = urljoin(page_url, raw_href)
        if not _is_official_url(full_url):
            continue
        title = re.sub(r"\s+", " ", anchor.get_text(" ", strip=True)).strip()
        if not title or len(title) < 2:
            continue
        key = (title.lower(), full_url)
        if key in seen:
            continue
        seen.add(key)
        links.append((title, full_url))
    return links


def _expand_query_terms(query: str) -> set[str]:
    base_words = set(re.findall(r"[a-zA-Z0-9]{2,}", query.lower()))
    expanded = set(base_words)
    for _, synonyms in TOPIC_KEYWORDS.items():
        if any(w in base_words for w in synonyms):
            expanded.update(synonyms)
    return expanded


def fetch_university_notices(category: str = "all") -> str:
    """
    Fetch latest official notices, circulars, datesheets, results,
    and announcements with dates and official links from J.C. Bose University.
    """
    try:
        html = _fetch_html(BASE_URL, timeout=6)
        soup = BeautifulSoup(html, "html.parser")
        all_links = _extract_links(soup, BASE_URL)

        notice_keywords = (
            "notice", "circular", "result", "datesheet", "date sheet",
            "admission", "exam", "scholarship", "placement", "walk-in",
            "interview", "counselling", "schedule", "phd", "mca", "b.tech",
            "notification", "tender", "recruitment", "merit", "list"
        )

        cat_lower = category.lower().strip()
        notices = []
        seen_urls = set()

        for title, url in all_links:
            combined = f"{title} {url}".lower()
            is_notice_like = (
                any(kw in combined for kw in notice_keywords)
                or url.lower().endswith(".pdf")
                or len(title) > 28
            )
            if not is_notice_like:
                continue
            if cat_lower and cat_lower != "all" and cat_lower not in combined:
                if not any(k in combined for k in ("notice", "circular", "announcement")):
                    continue

            if url in seen_urls:
                continue
            seen_urls.add(url)

            dates = DATE_PATTERN.findall(title)
            date_info = f" | Date: {', '.join(dates)}" if dates else ""
            notices.append(f"- {title}{date_info}\n  Link: {url}")

        if not notices:
            return f"No specific notices matched '{category}'. Official Website: {BASE_URL}"

        return f"Official Notices (Category: {category}) | Portal: {BASE_URL}\n" + "\n".join(notices[:22])

    except requests.RequestException as error:
        return f"Unable to fetch notices: {error}"


def fetch_campus_events_and_clubs(interest: str = "all") -> str:
    """
    Fetch live campus events, hackathons, workshops, seminars, fests, and
    official student clubs/societies from J.C. Bose University.
    """
    try:
        html = _fetch_html(BASE_URL, timeout=6)
        soup = BeautifulSoup(html, "html.parser")
        all_links = _extract_links(soup, BASE_URL)

        event_keywords = (
            "event", "hackathon", "workshop", "seminar", "conference", "fdp",
            "webinar", "fest", "culmyca", "club", "society", "manan", "srijan",
            "ieee", "nss", "ncc", "cultural", "competition", "symposium", "quiz"
        )

        matched_items = []
        seen_urls = set()
        candidate_pages = []

        for title, url in all_links:
            combined = f"{title} {url}".lower()
            if any(kw in combined for kw in event_keywords):
                if url not in seen_urls:
                    seen_urls.add(url)
                    dates = DATE_PATTERN.findall(title)
                    date_info = f" | Date: {', '.join(dates)}" if dates else ""
                    matched_items.append(f"- {title}{date_info}\n  Link: {url}")
                    if not url.lower().endswith(".pdf"):
                        candidate_pages.append((title, url))

        page_summaries = []
        with ThreadPoolExecutor(max_workers=2) as executor:
            future_map = {
                executor.submit(_fetch_html, url, 5): (title, url)
                for title, url in candidate_pages[:2]
            }
            for future in as_completed(future_map):
                title, url = future_map[future]
                try:
                    sub_text = _clean_text(BeautifulSoup(future.result(), "html.parser"))
                    if sub_text:
                        page_summaries.append(f"\nPAGE: {title} ({url})\n{sub_text[:2200]}")
                except Exception:
                    continue

        if not matched_items and not page_summaries:
            return f"No event/club announcements matched '{interest}'. Portal: {BASE_URL}"

        output = [f"Campus Events & Clubs (Filter: {interest}) | Portal: {BASE_URL}"]
        if matched_items:
            output.append("\n".join(matched_items[:18]))
        output.extend(page_summaries)
        return "\n".join(output)

    except requests.RequestException as error:
        return f"Unable to fetch campus events: {error}"


def search_university_website(query: str) -> str:
    """
    Parallel search across J.C. Bose University pages and official PDFs
    returning detailed extracted text and official source URLs.
    """
    try:
        html = _fetch_html(BASE_URL, timeout=6)
        soup = BeautifulSoup(html, "html.parser")

        all_links = _extract_links(soup, BASE_URL)
        homepage_text = _clean_text(BeautifulSoup(html, "html.parser"))

        results = [{
            "title": "Official Homepage",
            "url": BASE_URL,
            "text": homepage_text[:2000],
        }]

        raw_words = set(re.findall(r"[a-zA-Z0-9]{2,}", query.lower()))
        needs_pdf = bool(raw_words & PDF_TRIGGER_TERMS)
        query_terms = _expand_query_terms(query)
        scored_links = []

        for seed in SEED_URLS:
            all_links.append((seed.split("/")[-1].replace("-", " ").title(), seed))

        for title, url in all_links:
            if url.rstrip("/") == BASE_URL.rstrip("/"):
                continue
            searchable = f"{title} {url}".lower()
            score = sum(3 if word in title.lower() else 1 for word in query_terms if word in searchable)
            if score > 0:
                scored_links.append((score, title, url))

        scored_links.sort(key=lambda item: item[0], reverse=True)

        html_candidates = []
        pdf_links = []
        seen_urls = {BASE_URL}

        for _, title, url in scored_links:
            if url in seen_urls:
                continue
            seen_urls.add(url)
            if url.lower().endswith(".pdf"):
                pdf_links.append((title, url))
            else:
                html_candidates.append((title, url))

        with ThreadPoolExecutor(max_workers=3) as executor:
            html_futures = {
                executor.submit(_fetch_html, url, 5): (title, url)
                for title, url in html_candidates[:3]
            }
            for future in as_completed(html_futures):
                title, url = html_futures[future]
                try:
                    page_html = future.result()
                    if needs_pdf:
                        sub_soup = BeautifulSoup(page_html, "html.parser")
                        for sub_title, sub_url in _extract_links(sub_soup, url):
                            if sub_url not in seen_urls and sub_url.lower().endswith(".pdf"):
                                sub_search = f"{sub_title} {sub_url}".lower()
                                if any(w in sub_search for w in query_terms):
                                    seen_urls.add(sub_url)
                                    pdf_links.insert(0, (sub_title, sub_url))

                    page_text = _clean_text(BeautifulSoup(page_html, "html.parser"))
                    if page_text:
                        results.append({
                            "title": title,
                            "url": url,
                            "text": page_text[:2500],
                        })
                except Exception:
                    continue

        if needs_pdf and pdf_links:
            with ThreadPoolExecutor(max_workers=2) as executor:
                pdf_futures = {
                    executor.submit(_extract_pdf_relevant_text, pdf_url, query_terms): (pdf_title, pdf_url)
                    for pdf_title, pdf_url in pdf_links[:2]
                }
                for future in as_completed(pdf_futures):
                    pdf_title, pdf_url = pdf_futures[future]
                    try:
                        pdf_excerpt = future.result()
                        if pdf_excerpt:
                            results.append({
                                "title": f"PDF: {pdf_title}",
                                "url": pdf_url,
                                "text": pdf_excerpt[:3000],
                            })
                    except Exception:
                        continue

        output = [f"Search results for: '{query}'"]
        for item in results:
            output.append(f"\nTITLE: {item['title']}\nSOURCE: {item['url']}\nINFO: {item['text']}")

        if pdf_links:
            output.append("\nPDF LINKS:\n" + "\n".join(f"- {t}: {u}" for t, u in pdf_links[:6]))

        return "\n".join(output)

    except requests.RequestException as error:
        return f"Unable to access official website: {error}"