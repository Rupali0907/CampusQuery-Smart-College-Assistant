from app.agent import (
    AdmissionAgent,
    CampusInfoAgent,
    LinkCheckAgent,
    QueryRouterAgent,
)

def test_router_admission():
    router = QueryRouterAgent()
    assert 'ADMISSION_AGENT' in router.route('What is MCA eligibility?')

def test_router_campus():
    router = QueryRouterAgent()
    assert 'CAMPUS_INFO_AGENT' in router.route('Who is the Vice Chancellor?')

def test_admission_retrieval():
    agent = AdmissionAgent()
    hits = agent.retrieve('MCA Haryana SC 48%')
    assert len(hits) > 0

def test_campus_notice_retrieval():
    agent = CampusInfoAgent()
    hits = agent.retrieve('latest university notices')
    assert len(hits) > 0

def test_single_official_link_guardrail():
    guard = LinkCheckAgent()
    out = guard.verify_and_format(
        'MCA is a 2-year course. [https://jcboseustadm.samarth.edu.in/](https://jcboseustadm.samarth.edu.in/) and [https://example.com](https://example.com)',
        '[https://www.jcboseust.ac.in/](https://www.jcboseust.ac.in/)',
    )
    assert out.count('http') == 1
