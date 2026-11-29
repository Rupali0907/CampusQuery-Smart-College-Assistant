import re
import time
from google import genai
from google.genai import errors, types
from app.config import GEMINI_API_KEY, GEMINI_MODEL
from app.crawler import NoticeCrawlerAgent

_RESPONSE_CACHE: dict[str, str] = {}
_CRAWLER_AGENT = NoticeCrawlerAgent()

STOPWORDS = {
    "what", "are", "the", "of", "in", "for", "to", "is", "am", "can", "do", "does",
    "how", "much", "many", "tell", "me", "about", "please", "give", "and", "or", "on",
    "at", "by", "with", "from", "an", "a", "be", "was", "were", "will", "which", "who",
    "where", "when", "why", "there", "any", "have", "has", "had", "my", "i", "we", "you",
    "college", "university", "jcbose", "ymca", "faridabad", "student", "students",
    "exact", "rupees", "per", "present", "available", "details", "information",
    "offered", "conducted", "uploading", "pending", "kya", "hai", "hain", "ka", "ki",
    "ke", "liye", "batao", "btao", "karna", "krna", "aur"
}

HINDI_TO_ENG_MAP = {
    "प्रवेश": "admission",
    "योग्यता": "eligibility",
    "शुल्क": "fee",
    "फीस": "fee",
    "पुस्तकालय": "library",
    "लाइब्रेरी": "library",
    "छात्रावास": "hostel",
    "हॉस्टल": "hostel",
    "परीक्षा": "exam",
    "सूचना": "notice",
    "नोटिस": "notice",
    "परिणाम": "result",
    "विभागाध्यक्ष": "hod",
    "कुलपति": "vc",
    "छात्रवृत्ति": "scholarship",
    "संपर्क": "contact",
    "कटऑफ": "cutoff",
    "प्लेसमेंट": "placement",
    "क्लब": "club",
}

DEFAULT_RECENT_NOTICES: list[dict] = [
    {
        "topic": "End-Semester Theory Examinations Dec-2026 Dates",
        "keywords": [
            "theory", "end", "semester", "end-semester", "final", "exam", "exams", "examinations",
            "datesheet", "date-sheet", "dec", "december", "2026", "schedule", "odd"
        ],
        "content": (
            "- **UG & PG Final End-Semester Theory Exams (Except 1st Semester):** December 7 to December 18, 2026.\n"
            "- **1st Semester UG & PG End-Semester Theory Exams (Tentative):** December 15 to December 30, 2026."
        ),
        "official_link": "https://www.jcboseust.ac.in/notice_page?type=all",
    },
    {
        "topic": "Practical Examinations Dec-2026 Dates",
        "keywords": [
            "practical", "practicals", "viva", "lab", "exam", "exams", "examinations",
            "reappear", "regular", "dec", "december", "2026", "schedule"
        ],
        "content": (
            "- **Practical Examinations (1st, 3rd, 5th & 7th Sem Regular/Reappear):** November 25, 2026 to December 1, 2026."
        ),
        "official_link": "https://www.jcboseust.ac.in/notice_page?type=all",
    },
    {
        "topic": "Pending Documents & Migration Upload Deadline (AY 2026-27)",
        "keywords": [
            "document", "documents", "migration", "dmc", "shiksha", "setu", "erp",
            "deadline", "last", "date", "upload", "certificate"
        ],
        "content": (
            "- **Pending Documents & Migration Upload (Shiksha Setu ERP Portal):** Last date without late fee is November 30, 2026."
        ),
        "official_link": "https://www.jcboseust.ac.in/notice_page?type=all",
    },
    {
        "topic": "Latest University Notices Summary (November 2026)",
        "keywords": ["notice", "notices", "latest", "circular", "circulars", "update", "updates"],
        "content": (
            "- **19 Nov 2026:** Final End-Semester Theory Exams Dec-2026 (Dec 7 – Dec 18, 2026).\n"
            "- **17 Nov 2026:** Tentative 1st Sem End-Semester Theory Exams Dec-2026 (Dec 15 – Dec 30, 2026).\n"
            "- **13 Nov 2026:** Practical Examinations Schedule (Nov 25 – Dec 1, 2026).\n"
            "- **05 Nov 2026:** Pending Documents Upload on Shiksha Setu ERP (Last date: Nov 30, 2026)."
        ),
        "official_link": "https://www.jcboseust.ac.in/notice_page?type=all",
    },
]

DYNAMIC_NOTICES_KB: list[dict] = list(DEFAULT_RECENT_NOTICES) + _CRAWLER_AGENT.load_saved_notices()

ADMISSION_KB: list[dict] = [
    {
        "topic": "MCA Admission, Eligibility, Non-Maths Rule & Offline Entrance Exam",
        "keywords": [
            "mca", "master", "computer", "applications", "non-maths", "maths", "mathematics",
            "bcom", "b.com", "bca", "offline", "entrance", "test", "duration"
        ],
        "content": (
            "MCA (2 Years): Requires BCA / B.Sc. (CS/IT) / B.Voc. OR any graduation (e.g. B.Com., non-Maths B.Sc.) with Maths "
            "at Class 12th (10+2) or Graduation level, with minimum 50% marks (47.5% for Haryana SC/ST). Non-Maths graduates are "
            "eligible ONLY if they had Maths in Class 12th. Admission: Apply on Samarth portal + appear for offline entrance test on campus."
        ),
        "official_link": "https://jcboseustadm.samarth.edu.in/",
    },
    {
        "topic": "B.Tech Branches, Eligibility, Haryana Quota & JEE Main CRL Cutoffs",
        "keywords": [
            "btech", "b.tech", "engineering", "cse", "it", "ece", "mechanical", "civil",
            "electrical", "jee", "main", "hstes", "cutoff", "rank", "closing", "quota", "duration"
        ],
        "content": (
            "B.Tech (4 Years): CSE, IT, ECE, Electrical, Mechanical, Civil, Robotics & AI, Environmental Engg. "
            "Eligibility: 10+2 with Physics & Maths and minimum 45% marks (42.75% for Haryana SC/ST). Admission via HSTES "
            "counselling using JEE Main CRL rank (85% Haryana quota, 15% All India). Indicative CSE CRL closing ranks: "
            "AI ~18,000–28,000; HOGC ~25,000–42,000; EWS ~35,000–52,000; BC-A/B ~45,000–75,000; SC ~95,000–1,60,000."
        ),
        "official_link": "https://www.hstes.org.in/",
    },
    {
        "topic": "B.Tech Lateral Entry (LEET) for Diploma & B.Sc. Graduates",
        "keywords": ["leet", "lateral", "diploma", "2nd", "year", "second", "duration"],
        "content": (
            "B.Tech Lateral Entry (LEET): Direct admission into 2nd Year (3-Year duration) for 3-year Engineering Diploma or "
            "B.Sc. (with Maths) graduates with minimum 45% marks (42.75% for Haryana SC/ST) via HSTES online counselling."
        ),
        "official_link": "https://www.hstes.org.in/",
    },
    {
        "topic": "BBA Undergraduate Programme (NEP 3/4 Years)",
        "keywords": ["bba", "business", "administration", "commerce", "arts", "undergraduate", "ug", "12th", "eligibility", "duration"],
        "content": (
            "BBA (Bachelor of Business Administration): 3-year / 4-year (Honours under NEP) undergraduate programme. "
            "Eligibility: Passed 10+2 in any stream (Science, Commerce, Arts) with minimum 50% aggregate marks (47.5% for "
            "Haryana SC/ST). Apply online via Samarth eGov Admission Portal."
        ),
        "official_link": "https://jcboseustadm.samarth.edu.in/",
    },
    {
        "topic": "BCA Undergraduate Programme (NEP 3/4 Years)",
        "keywords": ["bca", "computer", "applications", "undergraduate", "ug", "12th", "eligibility", "duration"],
        "content": (
            "BCA (Bachelor of Computer Applications): 3-year / 4-year (Honours under NEP) undergraduate programme. "
            "Eligibility: Passed 10+2 in any stream with minimum 50% aggregate marks (47.5% for Haryana SC/ST). "
            "Apply online via Samarth eGov Admission Portal."
        ),
        "official_link": "https://jcboseustadm.samarth.edu.in/",
    },
    {
        "topic": "MBA Programme, Specializations, Eligibility & Entrance Scores",
        "keywords": ["mba", "management", "finance", "marketing", "hr", "cmat", "cat", "mat", "eligibility", "duration"],
        "content": (
            "MBA (2 Years; Finance, Marketing, HRM, International Business, Retail/Operations): Requires Bachelor's degree "
            "in any discipline with minimum 50% marks (47.5% for Haryana SC/ST). Selection via valid CMAT/CAT scores and "
            "university merit/entrance counselling on Samarth portal."
        ),
        "official_link": "https://jcboseustadm.samarth.edu.in/",
    },
    {
        "topic": "M.Tech Programmes, GATE Preference & Merit Selection",
        "keywords": ["mtech", "m.tech", "gate", "postgraduate", "pg", "mandatory", "eligibility", "duration"],
        "content": (
            "M.Tech (2 Years; CSE, VLSI/ECE, Mechanical, Electrical): Requires B.E./B.Tech in relevant branch with minimum "
            "50% marks (47.5% for Haryana SC/ST). GATE is NOT mandatory—GATE qualifiers get first preference, and remaining "
            "vacant seats fill via qualifying degree merit."
        ),
        "official_link": "https://jcboseustadm.samarth.edu.in/",
    },
    {
        "topic": "B.Sc. and M.Sc. Science Programmes Offered",
        "keywords": [
            "bsc", "b.sc", "msc", "m.sc", "programmes", "programs", "courses",
            "physics", "chemistry", "mathematics", "biotechnology", "microbiology", "science", "duration"
        ],
        "content": (
            "B.Sc. (Hons./Research) & M.Sc. (2 Years) programmes offered include Physics, Chemistry, Mathematics, "
            "Environmental Sciences, Biotechnology, and Microbiology. Eligibility requires 50% aggregate marks in the relevant "
            "qualifying stream (47.5% for Haryana SC/ST) via the Samarth admission portal."
        ),
        "official_link": "https://jcboseustadm.samarth.edu.in/",
    },
    {
        "topic": "Ph.D. Programmes, PET Entrance & NET/JRF Exemption",
        "keywords": ["phd", "ph.d", "doctorate", "research", "pet", "exempted", "exemption", "net", "jrf", "gate", "qualifying", "percentage"],
        "content": (
            "Ph.D. Admission: Requires a Master's degree in the relevant discipline with minimum 55% aggregate marks "
            "(52.25% for Haryana SC/ST). Candidates with valid UGC-NET / CSIR-NET / JRF / GATE / GPAT fellowships are "
            "exempted from the Ph.D. Entrance Test (PET) and appear directly for departmental interview."
        ),
        "official_link": "https://jcboseustadm.samarth.edu.in/",
    },
    {
        "topic": "Admission Portals Summary (Samarth eGov vs. HSTES)",
        "keywords": ["portal", "form", "apply", "website", "samarth", "hstes", "counselling"],
        "content": (
            "B.Tech & B.Tech LEET admissions use HSTES portal (hstes.org.in). MCA, MBA, BBA, BCA, M.Tech, B.Sc., M.Sc., and Ph.D. "
            "use the J. C. Bose University Samarth eGov portal (jcboseustadm.samarth.edu.in)."
        ),
        "official_link": "https://jcboseustadm.samarth.edu.in/",
    },
    {
        "topic": "Scholarships & Form Filling Process",
        "keywords": [
            "scholarship", "scholarships", "sc", "bc", "merit", "post-matric",
            "nsp", "concession", "form", "process", "apply"
        ],
        "content": (
            "Available scholarships include Haryana State Post-Matric Scholarship (SC/BC), NSP schemes, AICTE Pragati/Saksham, "
            "and university merit-cum-means concessions. Form process: Register/apply online on the respective portal (NSP / "
            "Haryana scholarship portal or official university circular), upload required documents, and complete verification "
            "through the department/university before the due date."
        ),
        "official_link": "https://www.jcboseust.ac.in/admissions",
    },
    {
        "topic": "Tuition & Programme Fee Policy",
        "keywords": ["fee", "fees", "tuition", "approximate", "course", "semester", "charges", "mess"],
        "content": (
            "Exact or approximate programme/semester tuition or hostel fees in rupees are not listed in the verified summary—please "
            "check the official fee notice/brochure on the university admissions portal."
        ),
        "official_link": "https://www.jcboseust.ac.in/admissions",
    },
]

CAMPUS_INFO_KB: list[dict] = [
    {
        "topic": "Department of Computer Applications (MCA / BCA) HOD",
        "keywords": ["hod", "chairperson", "head", "computer", "applications", "application", "mca", "bca", "manjeet"],
        "content": "Chairperson (HOD), Department of Computer Applications: Prof. (Dr.) Manjeet Singh.",
        "official_link": "https://www.jcboseust.ac.in/computer-applications",
    },
    {
        "topic": "Training & Placement Cell (TPO), Internships & Top Recruiters",
        "keywords": ["placement", "placements", "tpo", "companies", "company", "recruiter", "recruiters", "package", "job", "internship", "internships", "visit"],
        "content": (
            "Top companies visiting for campus placements through TPO include Samsung, Adobe, Amazon, TCS, Infosys, Wipro, "
            "Cognizant, HCL, Maruti Suzuki, Honda, and Escorts."
        ),
        "official_link": "https://www.jcboseust.ac.in/training-and-placement",
    },
    {
        "topic": "Pt. Deen Dayal Upadhyay Central Library Timings & Reading Hall",
        "keywords": ["library", "timing", "timings", "reading", "hall", "evening", "books", "hours", "open", "central"],
        "content": (
            "Pt. Deen Dayal Upadhyay Central Library opens from 9:00 AM to 5:00 PM on working days (book circulation). "
            "The air-conditioned Reading Hall remains open in the evening up to 8:00 PM / 9:00 PM during exam days."
        ),
        "official_link": "https://www.jcboseust.ac.in/library",
    },
    {
        "topic": "Student Clubs, Societies, Coding Culture & Annual Fest Elements Culmyca",
        "keywords": ["club", "clubs", "society", "societies", "coding", "manan", "ieee", "srijan", "fest", "culmyca", "elements", "cultural", "technical"],
        "content": (
            "Student clubs and societies include Manan (coding club), IEEE Student Branch, Srijan, Vivekanand Manch, and Samarpan. "
            "The annual cultural-technical fest is 'Elements Culmyca'."
        ),
        "official_link": "https://www.jcboseust.ac.in/",
    },
    {
        "topic": "University Overview, History, Location, Transport & NAAC 'A+' Grade",
        "keywords": [
            "location", "address", "old", "earlier", "name", "history", "founded", "1969",
            "government", "ugc", "aicte", "naac", "grade", "metro", "bus", "transport", "reach"
        ],
        "content": (
            "J. C. Bose University of Science & Technology, YMCA (formerly YMCA Institute of Engineering, est. 1969) is a "
            "Haryana State Govt University on NH-2 (Mathura Road), Sector-6, Faridabad-121006, near Escorts Mujesar Metro "
            "Station. UGC 2(f) & 12(B) recognized, AICTE approved, and NAAC 'A+' Grade accredited."
        ),
        "official_link": "https://www.jcboseust.ac.in/",
    },
    {
        "topic": "Vice Chancellor & Chancellor Administration",
        "keywords": ["vice", "chancellor", "vc", "sanjay", "kaushik", "governor", "administration", "head"],
        "content": "Vice Chancellor: Prof. Sanjay Kaushik. Chancellor: Hon'ble Governor of Haryana.",
        "official_link": "https://www.jcboseust.ac.in/vicechancellor",
    },
    {
        "topic": "Official Contact Email IDs & Reception Phone Numbers",
        "keywords": ["contact", "email", "phone", "ph", "number", "helpline", "registrar", "enquiry", "query", "office"],
        "content": (
            "Registrar Email: registrar@jcboseust.ac.in | Admission Helpdesk Email: admissions@jcboseust.ac.in | "
            "Reception Phone: +91-129-2310126."
        ),
        "official_link": "https://www.jcboseust.ac.in/contact-us",
    },
    {
        "topic": "Department of Computer Engineering (CSE & IT) HOD",
        "keywords": ["hod", "chairperson", "cse", "it", "computer", "engineering", "komal", "bhatia"],
        "content": "Chairperson (HOD), Department of Computer Engineering (CSE & IT): Prof. (Dr.) Komal Kumar Bhatia.",
        "official_link": "https://www.jcboseust.ac.in/computer-engineering",
    },
    {
        "topic": "Department of Electronics Engineering (ECE) HOD",
        "keywords": ["hod", "chairperson", "electronics", "ece", "communication", "munish", "vashishath"],
        "content": "Chairperson (HOD), Department of Electronics Engineering: Prof. (Dr.) Munish Vashishath.",
        "official_link": "https://www.jcboseust.ac.in/electronics-engineering",
    },
    {
        "topic": "Department of Mechanical Engineering HOD",
        "keywords": ["hod", "chairperson", "mechanical", "engineering", "tilak", "raj"],
        "content": "Chairperson (HOD), Department of Mechanical Engineering: Prof. (Dr.) Tilak Raj.",
        "official_link": "https://www.jcboseust.ac.in/mechanical-engineering",
    },
    {
        "topic": "Department of Management Studies (MBA / BBA) HOD",
        "keywords": ["hod", "chairperson", "management", "studies", "mba", "bba", "ashutosh", "nigam"],
        "content": "Chairperson (HOD), Department of Management Studies: Prof. (Dr.) Ashutosh Nigam.",
        "official_link": "https://www.jcboseust.ac.in/management-studies",
    },
    {
        "topic": "Campus Hostels (Boys & Girls Accommodation, Mess & Rules)",
        "keywords": ["hostel", "hostels", "boys", "girls", "room", "accommodation", "mess", "stay", "warden", "attendance"],
        "content": (
            "Separate on-campus hostels are available for boys and girls with furnished rooms, Wi-Fi, mess dining halls, "
            "RO water, and 24x7 security. Exact semester hostel/mess rupee charges and internal hostel attendance figures are "
            "not listed here—check the official hostel circular."
        ),
        "official_link": "https://www.jcboseust.ac.in/",
    },
    {
        "topic": "Campus Sports, Gymnasium, Canteen, Wi-Fi & Medical Health Centre",
        "keywords": ["sports", "ground", "cricket", "badminton", "gym", "medical", "doctor", "dispensary", "health", "canteen", "wifi", "wi-fi", "bank"],
        "content": (
            "Campus facilities include cricket, football, basketball, and volleyball grounds, indoor badminton/TT courts, "
            "gymnasium, campus-wide Wi-Fi, canteen/cafeteria, bank/ATM services, and an on-campus University Health Centre."
        ),
        "official_link": "https://www.jcboseust.ac.in/",
    },
    {
        "topic": "Anti-Ragging Policy & Student Grievance Cell",
        "keywords": ["ragging", "anti-ragging", "grievance", "complaint", "discipline", "safety", "security"],
        "content": (
            "J. C. Bose University enforces a strict zero-tolerance Anti-Ragging Policy as per UGC norms, supported by an "
            "Anti-Ragging Committee, Proctorial Board, and online Student Grievance Redressal portal."
        ),
        "official_link": "https://www.jcboseust.ac.in/",
    },
    {
        "topic": "Academic Calendar, Results, Admit Cards, Syllabus & Fee Notices",
        "keywords": ["result", "results", "admit", "card", "syllabus", "calendar", "academic", "refund", "notice", "notices"],
        "content": (
            "Exam results, admit cards, syllabi, academic calendar, and fee/refund circulars are published on the official "
            "university notice board."
        ),
        "official_link": "https://www.jcboseust.ac.in/notice_page?type=all",
    },
]

CAMPUS_ADMIN_KB = CAMPUS_INFO_KB

SYSTEM_MESSAGE = """You are CampusQuery, the official AI assistant for J. C. Bose University of Science & Technology, YMCA, Faridabad.

STRICT RULES:
1. Answer ONLY what the user asked in 2–4 short lines or compact bullet points. NO long paragraphs, NO filler intros.
2. ALWAYS use the facts given in VERIFIED RECORDS below. Never say "not listed" or "not specified" if the answer is present in VERIFIED RECORDS.
3. When the user asks about fees/tuition/charges in rupees, state ONLY that exact/approximate rupee fee figures are not listed in the verified summary and refer to the official link—NEVER mention cutoff ranks or course eligibility in a fee-only answer.
4. When asked about End-Semester Theory Exams, state ONLY the End-Semester Theory Exam dates.
5. Reply in the same language as the user (English, Hinglish, or Devanagari Hindi).
6. Use a Markdown table ONLY when comparing multiple courses.
7. End with strictly ONE link on a new line:
**Official Link:** <url>
"""


def normalize_hindi_tokens(text: str) -> str:
    enriched = text
    for hi_word, en_word in HINDI_TO_ENG_MAP.items():
        if hi_word in text:
            enriched += f" {en_word}"
    return enriched


def sync_official_notices(max_items: int = 8) -> int:
    global DYNAMIC_NOTICES_KB
    crawled = _CRAWLER_AGENT.crawl_and_index(max_items=max_items)
    uploaded_only = [
        item for item in DYNAMIC_NOTICES_KB if item["topic"].startswith("Uploaded Circular (OCR):")
    ]
    DYNAMIC_NOTICES_KB = uploaded_only + list(DEFAULT_RECENT_NOTICES) + crawled
    _RESPONSE_CACHE.clear()
    return len(DYNAMIC_NOTICES_KB)


def ingest_uploaded_pdf_bytes(file_name: str, pdf_bytes: bytes) -> bool:
    extracted = _CRAWLER_AGENT.extract_text_with_ocr(pdf_bytes, max_pages=4)
    if not extracted:
        return False
    name_tokens = re.findall(r"[a-z0-9]+", file_name.lower().replace(".pdf", ""))
    new_rec = {
        "topic": f"Uploaded Circular (OCR): {file_name}",
        "keywords": ["notice", "circular", "pdf", "uploaded", "latest", "ocr"] + name_tokens,
        "content": extracted[:4500],
        "official_link": "https://www.jcboseust.ac.in/notice_page?type=all",
    }
    DYNAMIC_NOTICES_KB.insert(0, new_rec)
    _CRAWLER_AGENT.save_notices([new_rec] + _CRAWLER_AGENT.load_saved_notices())
    _RESPONSE_CACHE.clear()
    return True


def _extract_meaningful_terms(text: str) -> list[str]:
    normalized = normalize_hindi_tokens(text)
    cleaned = re.sub(r"[^a-z0-9\.\-\s]", " ", normalized.lower())
    return [w for w in cleaned.split() if len(w) >= 2 and w not in STOPWORDS]


def _score_and_retrieve(query: str, kb: list[dict], top_k: int = 2) -> list[tuple[int, dict]]:
    terms = _extract_meaningful_terms(query)
    if not terms:
        return []

    scored = []
    for item in kb:
        topic_low = item["topic"].lower()
        keywords_low = [k.lower() for k in item.get("keywords", [])]
        content_low = item["content"].lower()

        score = 0
        for word in terms:
            if word in keywords_low:
                score += 10
            elif word in topic_low:
                score += 5
            elif word in content_low:
                score += 2

        if score > 0:
            scored.append((score, item))

    scored.sort(key=lambda x: x[0], reverse=True)
    return scored[:top_k]


class QueryRouterAgent:
    ADMISSION_SIGNALS = {
        "mca", "btech", "b.tech", "bba", "mba", "bca", "mtech", "m.tech",
        "bsc", "b.sc", "msc", "m.sc", "phd", "ph.d", "admission", "admissions",
        "eligibility", "eligible", "cutoff", "rank", "jee", "hstes", "samarth",
        "entrance", "gate", "cmat", "percentage", "marks", "scholarship", "leet",
        "diploma", "course", "courses", "programmes", "programs", "branch",
        "branches", "non-maths", "maths", "compare", "fee", "fees", "tuition",
        "duration", "pet", "exempted", "form", "process", "its", "it"
    }

    CAMPUS_SIGNALS = {
        "hod", "chairperson", "head", "vice", "chancellor", "vc", "library", "timing",
        "timings", "reading", "hall", "hostel", "hostels", "boys", "girls", "mess",
        "placement", "placements", "tpo", "companies", "company", "recruiter", "internship",
        "club", "clubs", "society", "societies", "fest", "culmyca", "manan",
        "contact", "email", "phone", "number", "address", "location", "naac",
        "sports", "medical", "canteen", "wifi", "ragging", "history", "earlier",
        "department", "notice", "notices", "circular", "datesheet", "exam", "exams",
        "examinations", "theory", "final", "practical", "practicals", "result",
        "latest", "deadline", "document", "documents", "shiksha", "setu", "erp", "odd",
        "uploaded", "ocr", "pdf"
    }

    def route(self, query: str, recent_history_text: str = "") -> list[str]:
        q_tokens = set(_extract_meaningful_terms(query))
        has_adm = bool(q_tokens & self.ADMISSION_SIGNALS)
        has_cam = bool(q_tokens & self.CAMPUS_SIGNALS)

        if not has_adm and not has_cam and recent_history_text:
            hist_tokens = set(_extract_meaningful_terms(recent_history_text))
            has_adm = bool(hist_tokens & self.ADMISSION_SIGNALS)
            has_cam = bool(hist_tokens & self.CAMPUS_SIGNALS)

        if has_adm and has_cam:
            return ["ADMISSION_AGENT", "CAMPUS_INFO_AGENT"]
        if has_cam:
            return ["CAMPUS_INFO_AGENT"]
        if has_adm:
            return ["ADMISSION_AGENT"]
        return ["ADMISSION_AGENT", "CAMPUS_INFO_AGENT"]


class AdmissionAgent:
    ROLE_PROMPT = "Use ADMISSION_KB facts to answer exact eligibility, duration, quota, entrance, scholarship process, or fee rules."

    def retrieve(self, query: str, top_k: int = 2) -> list[tuple[int, dict]]:
        return _score_and_retrieve(query, ADMISSION_KB, top_k=top_k)


class CampusInfoAgent:
    ROLE_PROMPT = "Use CAMPUS_INFO_KB / notice facts to answer exact timings, clubs, HODs, VC, hostels, placements, or exam/notice dates."

    def retrieve(self, query: str, top_k: int = 2) -> list[tuple[int, dict]]:
        q_terms = set(_extract_meaningful_terms(query))
        notice_words = {
            "notice", "notices", "circular", "datesheet", "exam", "exams", "examinations",
            "theory", "final", "practical", "practicals", "result", "latest",
            "deadline", "document", "documents", "shiksha", "setu", "erp", "odd",
            "uploaded", "ocr", "pdf"
        }

        if q_terms & notice_words:
            hits = _score_and_retrieve(query, DYNAMIC_NOTICES_KB, top_k=2)
            return hits if hits else [(10, DEFAULT_RECENT_NOTICES[0])]

        return _score_and_retrieve(query, CAMPUS_INFO_KB, top_k=top_k)


class LinkCheckAgent:
    def verify_and_format(self, raw_answer: str, fallback_link: str, top_record: dict | None = None, is_fee_query: bool = False) -> str:
        text = raw_answer.strip()
        if not is_fee_query and top_record and any(
            phrase in text.lower() for phrase in ["not listed", "not specified", "not detailed", "not provided"]
        ):
            text = top_record["content"]

        urls = re.findall(r"https?://[^\s\)\]>]+", text)
        if not urls:
            return f"{text}\n\n**Official Link:** {fallback_link}"

        primary_url = urls[0].rstrip(".,;")
        lines = text.splitlines()
        cleaned_lines = []
        link_added = False

        for line in lines:
            if "official link" in line.lower() or "official source" in line.lower():
                if not link_added:
                    cleaned_lines.append(f"**Official Link:** {primary_url}")
                    link_added = True
                continue
            cleaned_lines.append(line)

        result = "\n".join(cleaned_lines).strip()
        if not link_added:
            result = f"{result}\n\n**Official Link:** {primary_url}"
        return result


RouterAgent = QueryRouterAgent
AdmissionCutoffAgent = AdmissionAgent
CampusAdminAgent = CampusInfoAgent
GuardrailCitationAgent = LinkCheckAgent


class CampusQueryMultiAgentOrchestrator:
    def __init__(self):
        self.client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None
        self.router = QueryRouterAgent()
        self.admission_agent = AdmissionAgent()
        self.campus_agent = CampusInfoAgent()
        self.link_check_agent = LinkCheckAgent()
        self.models = [m for m in ["gemini-3.5-flash", GEMINI_MODEL, "gemini-2.5-flash"] if m]

    def _format_local_fallback(self, retrieved: list[tuple[int, dict]]) -> str:
        if not retrieved:
            return (
                "Official details for J. C. Bose University of Science & Technology, YMCA, Faridabad "
                "are available on the university portal.\n\n**Official Link:** https://www.jcboseust.ac.in/"
            )
        top = retrieved[0][1]
        return f"{top['content']}\n\n**Official Link:** {top['official_link']}"

    def run(self, messages: list[dict]) -> list[dict]:
        latest_user_msg = messages[-1]["content"].strip()
        recent_turns = messages[-5:-1]
        prev_user_msgs = [m["content"] for m in recent_turns if m["role"] == "user"]
        last_user_topic = prev_user_msgs[-1] if prev_user_msgs else ""

        cache_key = f"{latest_user_msg.lower()}|{len(recent_turns)}|{len(DYNAMIC_NOTICES_KB)}"
        if not recent_turns and cache_key in _RESPONSE_CACHE:
            return [{"role": "assistant", "content": _RESPONSE_CACHE[cache_key]}]

        q_lower = latest_user_msg.lower()
        q_words = set(re.findall(r"[a-z]+", q_lower))
        is_fee_query = bool(q_words & {"fee", "fees", "tuition", "rupees", "charges", "mess"})
        has_pronoun = bool(q_words & {"it", "its", "they", "their", "this", "that"})

        active_agents = self.router.route(latest_user_msg, last_user_topic if has_pronoun else "")
        adm_hits: list[tuple[int, dict]] = []
        cam_hits: list[tuple[int, dict]] = []
        directives: list[str] = []

        retrieval_query = f"{latest_user_msg} {last_user_topic}" if (has_pronoun and last_user_topic) else latest_user_msg

        if "ADMISSION_AGENT" in active_agents:
            adm_hits = self.admission_agent.retrieve(retrieval_query, top_k=2)
            directives.append(self.admission_agent.ROLE_PROMPT)
        if "CAMPUS_INFO_AGENT" in active_agents:
            cam_hits = self.campus_agent.retrieve(retrieval_query, top_k=2)
            directives.append(self.campus_agent.ROLE_PROMPT)

        selected: list[tuple[int, dict]] = []
        if adm_hits and cam_hits:
            selected = [adm_hits[0], cam_hits[0]]
        elif adm_hits:
            selected = adm_hits[:2]
        elif cam_hits:
            selected = cam_hits[:2]

        if is_fee_query:
            fee_rec = next((r for r in ADMISSION_KB if "Fee Policy" in r["topic"]), None)
            if fee_rec:
                selected = [(100, fee_rec)] + [s for s in selected if s[1]["topic"] != fee_rec["topic"]][:1]

        top_record = selected[0][1] if selected else None
        fallback_link = top_record["official_link"] if top_record else "https://www.jcboseust.ac.in/"

        if not self.client:
            return [{"role": "assistant", "content": self._format_local_fallback(selected)}]

        context_blocks = "\n\n".join(
            f"[{idx + 1}] {item['topic']}:\n{item['content']}\nOfficial URL: {item['official_link']}"
            for idx, (_, item) in enumerate(selected)
        )

        history_lines = "\n".join(
            f"{m['role'].upper()}: {m['content']}" for m in recent_turns
        )

        grounded_prompt = (
            f"{'\n'.join(directives)}\n\n"
            f"VERIFIED RECORDS:\n{context_blocks}\n\n"
            f"RECENT HISTORY:\n{history_lines if history_lines else 'None'}\n\n"
            f"QUESTION:\n{latest_user_msg}"
        )

        for model_name in self.models:
            try:
                response = self.client.models.generate_content(
                    model=model_name,
                    contents=grounded_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_MESSAGE,
                        temperature=0.0,
                        max_output_tokens=1024,
                    ),
                )
                if response and response.text:
                    verified_reply = self.link_check_agent.verify_and_format(
                        response.text, fallback_link, top_record=top_record, is_fee_query=is_fee_query
                    )
                    if not recent_turns:
                        _RESPONSE_CACHE[cache_key] = verified_reply
                    return [{"role": "assistant", "content": verified_reply}]
            except errors.APIError:
                time.sleep(0.2)
                continue
            except Exception:
                continue

        return [{"role": "assistant", "content": self._format_local_fallback(selected)}]


def create_agent() -> CampusQueryMultiAgentOrchestrator:
    return CampusQueryMultiAgentOrchestrator()