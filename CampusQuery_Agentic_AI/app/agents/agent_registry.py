from app.agent import (
    AdmissionAgent,
    CampusInfoAgent,
    LinkCheckAgent,
    QueryRouterAgent,
)
from app.crawler import NoticeCrawlerAgent

AGENT_REGISTRY = {
    'router': QueryRouterAgent,
    'admission': AdmissionAgent,
    'campus_info': CampusInfoAgent,
    'link_guardrail': LinkCheckAgent,
    'notice_crawler': NoticeCrawlerAgent,
}
