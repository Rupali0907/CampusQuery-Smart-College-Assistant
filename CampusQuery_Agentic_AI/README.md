# CampusQuery - Smart College Information System

Multi-Agent AI Assistant for **J. C. Bose University of Science & Technology, YMCA, Faridabad**.

## Key Features
- **5-Agent Architecture:** QueryRouterAgent, AdmissionAgent, CampusInfoAgent, LinkCheckAgent, and NoticeCrawlerAgent.
- **Hybrid PDF + Vision OCR:** Extracts native text via PyMuPDF and scanned circulars via Gemini Vision OCR.
- **Trilingual Query Understanding:** Supports English, Hinglish, and Devanagari Hindi.
- **Low-Latency Cache & Guardrails:** ~0.01s cached responses with strictly one verified official link per reply.

## How to Run
    streamlit run app/main.py