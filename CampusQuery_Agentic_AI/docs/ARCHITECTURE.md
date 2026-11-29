# System Architecture (5-Agent Pipeline)

1. **QueryRouterAgent:** Classifies incoming student/parent queries and chat history.
2. **AdmissionAgent:** Retrieves eligibility, reservation rules, entrance mode, and JEE/HSTES cutoffs.
3. **CampusInfoAgent:** Retrieves HODs, Vice Chancellor, library timings, hostels, and dated circulars.
4. **NoticeCrawlerAgent:** Crawls official notice boards and extracts digital/scanned PDFs via PyMuPDF + Vision OCR.
5. **LinkCheckAgent:** Enforces factual grounding and strictly one verified official URL per output.
