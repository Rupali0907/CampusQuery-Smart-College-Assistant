import json
import os
import re
import ssl
import urllib.parse
import urllib.request
import fitz  # PyMuPDF
from bs4 import BeautifulSoup
from google import genai
from google.genai import types
from app.config import GEMINI_API_KEY, GEMINI_MODEL

SYNCED_DB_PATH = os.path.join(os.path.dirname(__file__), "synced_notices.json")


class NoticeCrawlerAgent:
    """Agent 5: Crawls official notices & extracts text from digital + scanned PDFs via PyMuPDF + Gemini Vision OCR."""

    NOTICE_URLS = [
        "https://www.jcboseust.ac.in/notice_page?type=all",
        "https://www.jcboseust.ac.in/notice_page?type=exam",
    ]

    def __init__(self):
        self.client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None
        self.ocr_model = GEMINI_MODEL or "gemini-3.5-flash"

    def extract_text_with_ocr(self, pdf_bytes: bytes, max_pages: int = 3) -> str:
        """Extracts native PDF text via PyMuPDF; falls back to Gemini Vision OCR if scanned."""
        extracted_pages: list[str] = []
        try:
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            for page_idx in range(min(len(doc), max_pages)):
                page = doc[page_idx]
                native_text = page.get_text("text").strip()

                # If sufficient readable text exists, use fast native extraction
                if len(native_text) >= 60:
                    extracted_pages.append(native_text)
                    continue

                # Scanned / image-based PDF page -> Render PNG and run Gemini Vision OCR
                if self.client:
                    pix = page.get_pixmap(dpi=150)
                    img_bytes = pix.tobytes("png")
                    ocr_resp = self.client.models.generate_content(
                        model=self.ocr_model,
                        contents=[
                            types.Part.from_bytes(data=img_bytes, mime_type="image/png"),
                            "Extract all readable text, dates, courses, and deadlines from this university notice page accurately.",
                        ],
                        config=types.GenerateContentConfig(temperature=0.0),
                    )
                    if ocr_resp and ocr_resp.text:
                        extracted_pages.append(ocr_resp.text.strip())
            doc.close()
        except Exception:
            pass
        return "\n".join(extracted_pages).strip()

    def load_saved_notices(self) -> list[dict]:
        if os.path.exists(SYNCED_DB_PATH):
            try:
                with open(SYNCED_DB_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        return data
            except Exception:
                pass
        return []

    def save_notices(self, records: list[dict]) -> None:
        try:
            with open(SYNCED_DB_PATH, "w", encoding="utf-8") as f:
                json.dump(records, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def crawl_and_index(self, max_items: int = 6) -> list[dict]:
        """Crawls official notice pages, downloads new PDFs, runs OCR if needed, and saves to JSON."""
        existing = self.load_saved_notices()
        seen_topics = {item.get("topic", "").lower() for item in existing}
        ctx = ssl._create_unverified_context()
        newly_crawled: list[dict] = []

        for page_url in self.NOTICE_URLS:
            try:
                req = urllib.request.Request(
                    page_url,
                    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) CampusQueryCrawler/1.0"},
                )
                html = urllib.request.urlopen(req, timeout=8, context=ctx).read().decode("utf-8", errors="ignore")
                soup = BeautifulSoup(html, "html.parser")

                for row in soup.select("table tr"):
                    cols = [c.get_text(" ", strip=True) for c in row.find_all(["td", "th"])]
                    if len(cols) < 2 or len(cols[0]) < 10:
                        continue

                    title = cols[0]
                    pub_date = cols[-1] if cols[-1] != title else "Recent"
                    topic_key = f"Official Notice ({pub_date}): {title[:75]}"
                    if topic_key.lower() in seen_topics or title.lower() in {"title", "notice", "subject"}:
                        continue

                    # Check if row has an attached PDF link and extract text/OCR
                    pdf_body = ""
                    link_tag = row.find("a", href=True)
                    if link_tag and ".pdf" in link_tag["href"].lower():
                        pdf_url = urllib.parse.urljoin(page_url, link_tag["href"])
                        try:
                            pdf_req = urllib.request.Request(pdf_url, headers={"User-Agent": "Mozilla/5.0"})
                            pdf_bytes = urllib.request.urlopen(pdf_req, timeout=8, context=ctx).read()
                            pdf_body = self.extract_text_with_ocr(pdf_bytes, max_pages=2)
                        except Exception:
                            pdf_body = ""

                    seen_topics.add(topic_key.lower())
                    tokens = re.findall(r"[a-z0-9]+", f"{title} {pdf_body[:500]}".lower())
                    summary_text = (
                        f"Published Notice ({pub_date}): {title}. "
                        + (f"Extracted Details: {pdf_body[:1500]}" if pdf_body else "Refer to the official notice board for complete circular.")
                    )
                    newly_crawled.append({
                        "topic": topic_key,
                        "keywords": ["notice", "notices", "latest", "circular", "exam", "update"] + list(set(tokens)),
                        "content": summary_text,
                        "official_link": "https://www.jcboseust.ac.in/notice_page?type=all",
                    })
                    if len(newly_crawled) >= max_items:
                        break
            except Exception:
                continue

        combined = newly_crawled + existing
        if combined:
            self.save_notices(combined[:25])
        return combined[:25]