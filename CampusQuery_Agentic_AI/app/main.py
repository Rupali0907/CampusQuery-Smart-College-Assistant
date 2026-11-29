import base64
import os
import sys
import time
import streamlit as st

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app.agent import create_agent

st.set_page_config(
    page_title="CampusQuery - Smart College Information System",
    page_icon="🎓",
    layout="wide",
)


def find_local_college_image() -> str | None:
    """Finds college photo in assets/, project root, or via path written inside assets/college_photo."""
    assets_dir = os.path.join(ROOT_DIR, "assets")

    # 1. Check if assets/college_photo text file contains the image path
    pointer_file = os.path.join(assets_dir, "college_photo")
    if os.path.isfile(pointer_file):
        try:
            with open(pointer_file, "r", encoding="utf-8", errors="ignore") as f:
                custom_path = f.read().strip().strip('"').strip("'")
                if custom_path and os.path.isfile(custom_path):
                    return custom_path
        except Exception:
            pass

    # 2. Check Desktop default path if present
    desktop_photo = r"C:\Users\USER\Desktop\photo.jpg"
    if os.path.isfile(desktop_photo):
        return desktop_photo

    # 3. Scan project folders for any image file
    search_dirs = [
        assets_dir,
        ROOT_DIR,
        os.path.join(ROOT_DIR, "images"),
        os.path.dirname(__file__),
    ]
    valid_exts = (".jpg", ".jpeg", ".png", ".webp")
    ignore_names = ("logo", "icon", "favicon")

    for folder in search_dirs:
        if not os.path.isdir(folder):
            continue
        for fname in os.listdir(folder):
            low = fname.lower()
            if low.endswith(valid_exts) and not any(ig in low for ig in ignore_names):
                return os.path.join(folder, fname)
    return None


def get_blurred_background_css() -> str:
    """Applies full-screen bright, lightly blurred college background image."""
    img_path = find_local_college_image()

    if img_path and os.path.exists(img_path):
        ext = os.path.splitext(img_path)[1].lower()
        mime_type = (
            "image/png"
            if ext == ".png"
            else "image/webp"
            if ext == ".webp"
            else "image/jpeg"
        )
        with open(img_path, "rb") as img_file:
            encoded_img = base64.b64encode(img_file.read()).decode("utf-8")

        bg_layer = f"""
        [data-testid="stAppViewContainer"]::before {{
            content: "";
            position: fixed;
            top: 0;
            left: 0;
            width: 100vw;
            height: 100vh;
            background-image: linear-gradient(rgba(10, 15, 28, 0.32), rgba(10, 15, 28, 0.42)),
                              url("data:{mime_type};base64,{encoded_img}");
            background-size: cover;
            background-position: center;
            background-repeat: no-repeat;
            filter: blur(2px) brightness(1.08);
            transform: scale(1.02);
            z-index: 0;
            pointer-events: none;
        }}
        """
    else:
        bg_layer = """
        [data-testid="stAppViewContainer"]::before {
            content: "";
            position: fixed;
            inset: 0;
            background: radial-gradient(circle at top left, #1E3A8A 0%, #0F172A 55%, #020617 100%);
            z-index: 0;
            pointer-events: none;
        }
        """

    return f"""
    <style>
    [data-testid="stAppViewContainer"] {{
        background: transparent !important;
    }}
    [data-testid="stHeader"] {{
        background: transparent !important;
    }}
    [data-testid="stBottom"] {{
        background: transparent !important;
    }}
    [data-testid="stBottom"] > div {{
        background: transparent !important;
    }}
    {bg_layer}
    .main .block-container {{
        position: relative;
        z-index: 1;
    }}
    section[data-testid="stSidebar"] {{
        background-color: rgba(15, 23, 42, 0.84) !important;
        backdrop-filter: blur(10px);
        border-right: 1px solid rgba(148, 163, 184, 0.22);
    }}
    .hero-banner {{
        background: linear-gradient(135deg, rgba(30, 58, 138, 0.78) 0%, rgba(15, 23, 42, 0.84) 100%);
        backdrop-filter: blur(8px);
        padding: 1.4rem 1.8rem;
        border-radius: 12px;
        border: 1px solid rgba(148, 163, 184, 0.28);
        margin-bottom: 1.2rem;
    }}
    .hero-title {{
        color: #FFFFFF;
        font-size: 1.7rem;
        font-weight: 700;
        margin: 0;
    }}
    .hero-sub {{
        color: #CBD5E1;
        font-size: 0.95rem;
        margin-top: 0.3rem;
    }}
    .latency-badge {{
        display: inline-block;
        background-color: rgba(30, 41, 59, 0.92);
        color: #38BDF8;
        font-size: 0.78rem;
        padding: 2px 10px;
        border-radius: 12px;
        border: 1px solid #334155;
        margin-top: 6px;
    }}
    div[data-testid="stChatMessage"] {{
        background-color: rgba(15, 23, 42, 0.82);
        backdrop-filter: blur(6px);
        border-radius: 12px;
        padding: 0.75rem 1rem;
        border: 1px solid rgba(148, 163, 184, 0.18);
    }}
    </style>
    """


st.markdown(get_blurred_background_css(), unsafe_allow_html=True)

PROFILE_SAMPLE_QUESTIONS: dict[str, list[str]] = {
    "General Visitor": [
        "Where is J.C. Bose University located and what is its NAAC grade?",
        "Who is the current Vice Chancellor of J.C. Bose University?",
        "What are the official admission email ID and reception phone number?",
        "What are the latest university notices?",
    ],
    "12th Pass (UG Aspirant)": [
        "Which B.Tech branches are available and how does HSTES counselling work?",
        "What was the indicative JEE Main closing rank for B.Tech CSE?",
        "What is the eligibility for BCA and BBA after 12th?",
        "Are Haryana SC/ST students eligible for marks relaxation in UG courses?",
    ],
    "Graduate (PG Aspirant)": [
        "I have 48% in BCA and belong to Haryana SC category, am I eligible for MCA?",
        "Can a non-Maths B.Sc. or B.Com. graduate apply for MCA?",
        "How does M.Tech admission work and is GATE mandatory?",
        "Compare MBA, MCA, and M.Tech in duration, eligibility, and admission mode.",
    ],
    "Current Student": [
        "When will practical examinations be conducted for Dec-2026 exams?",
        "What are the timings of the Central Library and evening Reading Hall?",
        "Who is the HOD of the Department of Computer Applications?",
        "Which student clubs and annual festival are active on campus?",
    ],
    "Parent / Guardian": [
        "Is J.C. Bose University a Haryana State Government & UGC recognized university?",
        "Are separate boys and girls hostel facilities available on campus?",
        "Which top companies visit the campus for placements (TPO)?",
        "What medical and sports facilities are available for students on campus?",
    ],
}


@st.cache_resource
def get_agent():
    return create_agent()


def build_transcript_markdown(messages: list[dict]) -> str:
    lines = ["# CampusQuery - Smart College Information System (Session Transcript)\n"]
    for msg in messages:
        role = "Student" if msg["role"] == "user" else "CampusQuery Assistant"
        lines.append(f"### {role}\n{msg['content']}\n")
    return "\n".join(lines)


if "messages" not in st.session_state:
    st.session_state.messages = []

st.markdown(
    """
    <div class="hero-banner">
        <p class="hero-title">🎓 CampusQuery - Smart College Information System</p>
        <p class="hero-sub">J. C. Bose University of Science & Technology, YMCA, Faridabad • Multi-Agent Admission & Campus Assistant</p>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Student Settings")
    profile = st.selectbox(
        "Select Applicant Profile",
        list(PROFILE_SAMPLE_QUESTIONS.keys()),
    )

    st.caption(f"Sample Questions for {profile}:")
    selected_quick = None
    for idx, qp in enumerate(PROFILE_SAMPLE_QUESTIONS[profile]):
        if st.button(qp, key=f"qp_{profile}_{idx}", use_container_width=True):
            selected_quick = qp

    st.markdown("---")
    if st.session_state.messages:
        st.download_button(
            label="Download Chat (.md)",
            data=build_transcript_markdown(st.session_state.messages),
            file_name="CampusQuery_Transcript.md",
            mime="text/markdown",
            use_container_width=True,
        )
    if st.button("Clear Chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant" and "latency" in msg:
            st.markdown(
                f"<span class='latency-badge'>⚡ Response time: {msg['latency']:.2f}s</span>",
                unsafe_allow_html=True,
            )

user_input = st.chat_input("Search here...")
active_prompt = selected_quick or user_input

if active_prompt:
    st.session_state.messages.append({"role": "user", "content": active_prompt})
    with st.chat_message("user"):
        st.markdown(active_prompt)

    agent = get_agent()
    contextual_prompt = (
        f"[Applicant Profile: {profile}] {active_prompt}"
        if profile != "General Visitor"
        else active_prompt
    )
    history_payload = [
        {"role": m["role"], "content": m["content"]}
        for m in st.session_state.messages[:-1]
    ] + [{"role": "user", "content": contextual_prompt}]

    with st.chat_message("assistant"):
        with st.spinner("Consulting CampusQuery Agents..."):
            t0 = time.perf_counter()
            reply_blocks = agent.run(history_payload)
            elapsed = time.perf_counter() - t0
            answer_text = reply_blocks[0]["content"]
            st.markdown(answer_text)
            st.markdown(
                f"<span class='latency-badge'>⚡ Response time: {elapsed:.2f}s</span>",
                unsafe_allow_html=True,
            )

    st.session_state.messages.append(
        {"role": "assistant", "content": answer_text, "latency": elapsed}
    )
    if selected_quick:
        st.rerun()