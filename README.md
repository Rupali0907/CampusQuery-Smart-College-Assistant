# 🎓 CampusQuery – Smart College Information System

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Frontend-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![Google Gemini](https://img.shields.io/badge/AI-Gemini%203.5%20Flash-4285F4?logo=google&logoColor=white)
![University](https://img.shields.io/badge/YMCA%20UST-Faridabad-success)

**CampusQuery** is a lightweight, hallucination-free **5-Agent AI Assistant** built for **J. C. Bose University of Science & Technology, YMCA, Faridabad**. It answers admission, eligibility, exam circular, and campus queries strictly from verified university records while enforcing **1 verified official link** per response.

---

## ✨ Key Features

* **Zero Hallucination & Strict Guardrails:** Blocks unverified fee figures and enforces strictly **one official link** per answer.
* **4-Turn Context Memory:** Understands follow-up pronouns (`it`, `its`, `they`) across consecutive student queries.
* **Hinglish & Hindi Support:** Resolves mixed Hindi-English queries seamlessly via custom keyword mapping.
* **Scanned Circular OCR:** Reads both digital PDFs (`PyMuPDF`) and scanned image circulars (`Gemini Vision OCR`).
* **Ultra-Fast Caching:** Uses `_RESPONSE_CACHE` for `~0.01s` repeat query latency along with an offline local KB fallback.

---

## 🏗️ System Architecture

![System Architecture](screenshots/architecture.png.png)

| Agent | Role & Responsibility |
| :--- | :--- |
| **`QueryRouterAgent`** | Detects query intent (Admission vs. Campus) and resolves follow-up context using the last 4 chat turns. |
| **`AdmissionAgent`** | Searches `ADMISSION_KB` (MCA, B.Tech, MBA, BCA, M.Tech, Ph.D., SC/ST relaxations, JEE cutoffs). |
| **`CampusInfoAgent`** | Searches `CAMPUS_INFO_KB` & `DYNAMIC_NOTICES_KB` (HODs, VC, Central Library, hostels, contacts, exam dates). |
| **`NoticeCrawlerAgent`** | Extracts text from digital PDFs (`PyMuPDF`) and scanned university circulars (`Gemini Vision OCR`). |
| **`LinkCheckAgent`** | Removes unverified rupee amounts and validates strictly **1 verified Official Link** per reply. |

---

## 📸 Live Application Screenshots

| Home Interface | Official University Contact Query |
| :---: | :---: |
| ![Home UI](screenshots/home.png) | ![Contact Query](screenshots/official.png) |

| B.Tech CSE Eligibility Query |
| :---: |
| ![B.Tech Eligibility](screenshots/b.tech_eligibility.png) |

---

## 🛠️ Tech Stack

* **Frontend & Backend:** Python 3.10+, Streamlit
* **LLM & Vision OCR:** Google Gemini (`gemini-3.5-flash` via `google-genai` SDK)
* **Document Processing:** PyMuPDF (`fitz`)
* **Optimization:** In-memory `_RESPONSE_CACHE` + Offline Knowledge Base Fallback

---

## 📂 Project Structure

```text
CampusQuery_Agentic_AI/
├── app/
│   ├── main.py              # Streamlit UI, custom styling & chat interface
│   ├── agent.py             # 5-Agent orchestration, caching & guardrails
│   └── config.py            # Environment & model configuration
├── assets/                  # UI background & static visual assets
├── screenshots/             # Architecture & live demo screenshots
├── scripts/                 # Data ingestion & crawler utilities
├── tests/                   # Query routing & response validation tests
├── requirements.txt         # Python dependencies
├── run_app.bat              # One-click Windows launch script
└── .gitignore               # Excludes .env, .venv,

Author & Project Details
Developed By: Rupali Srivastava (25001602046)

Program: Master of Computer Applications (MCA), 2025–2026

University: J. C. Bose University of Science & Technology, YMCA, Faridabad

Project Supervisor: Dr. Vedpal, Department of Computer Science & Applications
