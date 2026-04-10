import streamlit as st
import json
import base64
import random
from formulas import FORMULAS

st.set_page_config(
    page_title="CFA I — Formula Review",
    page_icon="📊",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# ── CSS ──────────────────────────────────────────────────────────────────────

st.markdown("""
<style>
/* Question card */
.q-card {
    background: #f0f4ff;
    border-radius: 14px;
    padding: 22px 20px 18px 20px;
    border-left: 5px solid #2563eb;
    margin-bottom: 18px;
}
.q-text {
    font-size: 1.12em;
    line-height: 1.6;
    color: #1e293b;
}
.badge {
    display: inline-block;
    background: #dbeafe;
    color: #1e40af;
    border-radius: 20px;
    padding: 2px 10px;
    font-size: 0.75em;
    margin-bottom: 10px;
    font-weight: 600;
    letter-spacing: 0.02em;
}
/* Formula reveal box */
.formula-box {
    background: #0f172a;
    color: #7dd3fc;
    font-family: 'Courier New', monospace;
    font-size: 1.3em;
    border-radius: 12px;
    padding: 18px 22px;
    margin: 14px 0 10px 0;
    text-align: center;
    letter-spacing: 0.04em;
    line-height: 1.5;
}
/* Variables box */
.vars-box {
    background: #f1f5f9;
    border-radius: 8px;
    padding: 10px 14px;
    font-size: 0.87em;
    color: #475569;
    margin: 6px 0;
    line-height: 1.7;
}
/* Explanation box */
.explain-box {
    background: #fefce8;
    border-left: 4px solid #eab308;
    border-radius: 0 8px 8px 0;
    padding: 12px 16px;
    font-size: 0.91em;
    color: #1e293b;
    margin: 8px 0;
    line-height: 1.6;
}
/* Session code */
.code-wrap {
    font-family: monospace;
    font-size: 0.68em;
    word-break: break-all;
    background: #f8fafc;
    border: 1px dashed #94a3b8;
    border-radius: 8px;
    padding: 12px;
    color: #334155;
    line-height: 1.6;
}
/* Stat number */
.stat-num {
    font-size: 1.6em;
    font-weight: 700;
    color: #2563eb;
    line-height: 1;
}
.stat-label {
    font-size: 0.75em;
    color: #64748b;
    text-transform: uppercase;
    letter-spacing: 0.05em;
}
</style>
""", unsafe_allow_html=True)

# ── Helpers ───────────────────────────────────────────────────────────────────

def encode_progress(progress: dict) -> str:
    data = json.dumps(progress, separators=(',', ':'))
    return base64.urlsafe_b64encode(data.encode()).decode()


def decode_progress(code: str):
    try:
        data = base64.urlsafe_b64decode(code.strip().encode()).decode()
        result = json.loads(data)
        if isinstance(result, dict):
            return result
    except Exception:
        pass
    return None


def get_weight(progress: dict, q_id: str) -> int:
    """Spaced repetition weights: struggling > unseen > in-progress > mastered."""
    if q_id not in progress:
        return 3
    c, i = progress[q_id]
    if i > c:
        return 6       # struggling — show most often
    elif c >= 3 and c > i:
        return 1       # mastered — show least often
    else:
        return 2       # in progress


def pick_question(pool, progress, exclude_id=None):
    weights = []
    for f in pool:
        w = 0 if f["id"] == exclude_id else get_weight(progress, f["id"])
        weights.append(w)
    total = sum(weights)
    if total == 0:
        weights = [1 if f["id"] != exclude_id else 0 for f in pool]
        total = sum(weights)
    r = random.random() * total
    cumulative = 0
    for f, w in zip(pool, weights):
        cumulative += w
        if r < cumulative:
            return f
    return pool[-1]


def make_quiz_options(all_formulas, correct):
    """Return list of 4 shuffled formula dicts (1 correct + 3 wrong)."""
    # Prefer distractors from the same topic (more challenging)
    same = [f for f in all_formulas if f["topic"] == correct["topic"] and f["id"] != correct["id"]]
    other = [f for f in all_formulas if f["topic"] != correct["topic"]]
    random.shuffle(same)
    random.shuffle(other)
    pool = same + other
    wrong = pool[:3]
    options = wrong + [correct]
    random.shuffle(options)
    return options


def compute_stats(progress, total_formulas):
    answered = sum(sum(v) for v in progress.values())
    correct_total = sum(v[0] for v in progress.values())
    accuracy = round(correct_total / answered * 100) if answered else 0
    mastered = sum(1 for v in progress.values() if v[0] >= 3 and v[0] > v[1])
    to_review = sum(1 for v in progress.values() if v[1] > v[0])
    attempted = len(progress)
    return dict(
        accuracy=accuracy,
        mastered=mastered,
        to_review=to_review,
        attempted=attempted,
        total=total_formulas,
        answered=answered,
    )


def record_answer(q_id, correct: bool):
    p = st.session_state.progress
    if q_id not in p:
        p[q_id] = [0, 0]
    if correct:
        p[q_id][0] += 1
        st.session_state.streak += 1
    else:
        p[q_id][1] += 1
        st.session_state.streak = 0


def load_new_question():
    pool = get_pool()
    if not pool:
        pool = FORMULAS
    q = pick_question(pool, st.session_state.progress, st.session_state.last_q_id)
    st.session_state.current_q = q
    st.session_state.last_q_id = q["id"]
    st.session_state.show_answer = False
    st.session_state.quiz_options = (
        make_quiz_options(FORMULAS, q) if st.session_state.mode == "quiz" else None
    )
    st.session_state.quiz_result = None


def get_pool():
    if st.session_state.topic_filter == "All Topics":
        return FORMULAS
    return [f for f in FORMULAS if f["topic"] == st.session_state.topic_filter]


# ── State init ────────────────────────────────────────────────────────────────

TOPICS = ["All Topics"] + sorted(set(f["topic"] for f in FORMULAS))

DEFAULTS = {
    "started": False,
    "progress": {},
    "mode": "flashcard",
    "topic_filter": "All Topics",
    "current_q": None,
    "show_answer": False,
    "quiz_options": None,
    "quiz_result": None,
    "last_q_id": None,
    "streak": 0,
}
for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v

# ── LANDING PAGE ──────────────────────────────────────────────────────────────

if not st.session_state.started:
    st.markdown("# 📊 CFA Level I — Formula Review")
    st.markdown(
        "Master every formula for the **May 2026** sitting. "
        "Flashcards, quizzes, and smart repetition that surfaces what you miss most."
    )
    st.divider()

    col_left, col_right = st.columns(2, gap="large")

    with col_left:
        st.markdown("### Start fresh")
        st.caption(f"{len(FORMULAS)} formulas across 9 topic areas.")
        if st.button("Begin →", use_container_width=True, type="primary"):
            st.session_state.progress = {}
            st.session_state.started = True
            load_new_question()
            st.rerun()

    with col_right:
        st.markdown("### Resume session")
        st.caption("Paste your session code to restore progress on any device.")
        code_input = st.text_area(
            "Session code",
            height=100,
            label_visibility="collapsed",
            placeholder="Paste your session code here…",
        )
        if st.button("Load Progress →", use_container_width=True):
            if code_input.strip():
                decoded = decode_progress(code_input)
                if decoded is not None:
                    st.session_state.progress = decoded
                    st.session_state.started = True
                    load_new_question()
                    st.rerun()
                else:
                    st.error("Could not read that code — double-check and try again.")
            else:
                st.warning("Please paste a session code first.")

    st.divider()
    st.markdown(
        "**Topics covered:** Quantitative Methods · Economics · Financial Reporting & Analysis · "
        "Corporate Finance · Equity · Fixed Income · Derivatives · Alternatives · Portfolio Management"
    )
    st.stop()

# ── MAIN APP ──────────────────────────────────────────────────────────────────

if st.session_state.current_q is None:
    load_new_question()

q = st.session_state.current_q
stats = compute_stats(st.session_state.progress, len(FORMULAS))

# ── Header ────────────────────────────────────────────────────────────────────

top_left, top_right = st.columns([4, 1])
with top_left:
    st.markdown("### 📊 CFA I — Formula Review")
with top_right:
    if st.button("Home", use_container_width=True):
        st.session_state.started = False
        st.rerun()

# ── Stats bar ─────────────────────────────────────────────────────────────────

s1, s2, s3, s4 = st.columns(4)
with s1:
    st.markdown(f'<div class="stat-num">{stats["accuracy"]}%</div><div class="stat-label">Accuracy</div>', unsafe_allow_html=True)
with s2:
    st.markdown(f'<div class="stat-num">{stats["mastered"]}</div><div class="stat-label">Mastered</div>', unsafe_allow_html=True)
with s3:
    st.markdown(f'<div class="stat-num">{stats["to_review"]}</div><div class="stat-label">To Review</div>', unsafe_allow_html=True)
with s4:
    st.markdown(f'<div class="stat-num">{st.session_state.streak}</div><div class="stat-label">Streak 🔥</div>', unsafe_allow_html=True)

# Progress bar
pct = int(stats["mastered"] / stats["total"] * 100)
st.progress(pct, text=f"{stats['mastered']} / {stats['total']} formulas mastered")

st.divider()

# ── Controls ──────────────────────────────────────────────────────────────────

ctrl_left, ctrl_right = st.columns([1, 2])
with ctrl_left:
    mode_choice = st.radio(
        "Mode",
        ["Flashcard", "Quiz"],
        horizontal=True,
        index=0 if st.session_state.mode == "flashcard" else 1,
    )
    if mode_choice.lower() != st.session_state.mode:
        st.session_state.mode = mode_choice.lower()
        load_new_question()
        st.rerun()

with ctrl_right:
    topic_choice = st.selectbox(
        "Topic",
        TOPICS,
        index=TOPICS.index(st.session_state.topic_filter),
    )
    if topic_choice != st.session_state.topic_filter:
        st.session_state.topic_filter = topic_choice
        load_new_question()
        st.rerun()

# ── Question card ─────────────────────────────────────────────────────────────

st.markdown(
    f"""
    <div class="q-card">
        <span class="badge">{q["topic"]} &nbsp;·&nbsp; {q["subtopic"]}</span><br/>
        <div class="q-text"><strong>{q["question"]}</strong></div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── FLASHCARD MODE ────────────────────────────────────────────────────────────

if st.session_state.mode == "flashcard":

    if not st.session_state.show_answer:
        fc1, fc2 = st.columns(2)
        with fc1:
            if st.button("Reveal Answer", use_container_width=True, type="primary"):
                st.session_state.show_answer = True
                st.rerun()
        with fc2:
            if st.button("Skip →", use_container_width=True):
                load_new_question()
                st.rerun()
    else:
        st.markdown(f'<div class="formula-box">{q["formula"]}</div>', unsafe_allow_html=True)

        # Format variables as bullet points
        var_lines = " &nbsp;|&nbsp; ".join(
            f"<span style='color:#0ea5e9'>{v.split('=')[0].strip()}</span> = {v.split('=',1)[1].strip()}"
            if "=" in v else v
            for v in q["variables"].split("|")
        )
        st.markdown(f'<div class="vars-box">{var_lines}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="explain-box">{q["explanation"]}</div>', unsafe_allow_html=True)

        if q.get("tip"):
            with st.expander("Exam tip"):
                st.info(q["tip"])

        st.markdown("---")
        st.markdown("**Did you know this formula?**")
        yes_col, no_col = st.columns(2)
        with yes_col:
            if st.button("✓  Yes, knew it", use_container_width=True, type="primary"):
                record_answer(q["id"], True)
                load_new_question()
                st.rerun()
        with no_col:
            if st.button("✗  No, missed it", use_container_width=True):
                record_answer(q["id"], False)
                load_new_question()
                st.rerun()

# ── QUIZ MODE ─────────────────────────────────────────────────────────────────

else:
    options = st.session_state.quiz_options or make_quiz_options(FORMULAS, q)
    result = st.session_state.quiz_result
    correct_idx = next(i for i, o in enumerate(options) if o["id"] == q["id"])

    if result is None:
        st.markdown("**Choose the correct formula:**")
        for i, opt in enumerate(options):
            label = f"{chr(65 + i)})  {opt['formula']}"
            if st.button(label, key=f"opt_{i}", use_container_width=True):
                is_correct = opt["id"] == q["id"]
                st.session_state.quiz_result = "correct" if is_correct else f"wrong_{i}"
                record_answer(q["id"], is_correct)
                st.rerun()
    else:
        # Show result feedback
        for i, opt in enumerate(options):
            label = f"{chr(65 + i)})  {opt['formula']}"
            if i == correct_idx:
                st.success(f"✓  {label}")
            elif result == f"wrong_{i}":
                st.error(f"✗  {label}")
            else:
                st.markdown(f"&emsp;{label}")

        st.markdown("")
        if result == "correct":
            st.success("Correct! Well done.")
        else:
            st.error("Incorrect — study the formula below.")

        st.markdown(f'<div class="formula-box">{q["formula"]}</div>', unsafe_allow_html=True)

        var_lines = " &nbsp;|&nbsp; ".join(
            f"<span style='color:#0ea5e9'>{v.split('=')[0].strip()}</span> = {v.split('=',1)[1].strip()}"
            if "=" in v else v
            for v in q["variables"].split("|")
        )
        st.markdown(f'<div class="vars-box">{var_lines}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="explain-box">{q["explanation"]}</div>', unsafe_allow_html=True)

        if q.get("tip"):
            with st.expander("Exam tip"):
                st.info(q["tip"])

        st.markdown("---")
        if st.button("Next Question →", use_container_width=True, type="primary"):
            load_new_question()
            st.rerun()

# ── Session code ──────────────────────────────────────────────────────────────

st.divider()
with st.expander("📋  Session Code — copy to sync across devices"):
    code = encode_progress(st.session_state.progress)
    st.markdown(
        "Copy this code and paste it on any other device (iPhone, laptop) to pick up exactly where you left off."
    )
    st.code(code, language=None)
    st.caption(
        f"This code encodes your progress on {len(st.session_state.progress)} formula(s). "
        "Save it somewhere safe — it's your only way to restore your session."
    )

# ── Topic breakdown ───────────────────────────────────────────────────────────

with st.expander("📈  Progress by Topic"):
    topic_stats = {}
    for f in FORMULAS:
        t = f["topic"]
        if t not in topic_stats:
            topic_stats[t] = {"total": 0, "mastered": 0, "to_review": 0}
        topic_stats[t]["total"] += 1
        if f["id"] in st.session_state.progress:
            c, i = st.session_state.progress[f["id"]]
            if c >= 3 and c > i:
                topic_stats[t]["mastered"] += 1
            elif i > c:
                topic_stats[t]["to_review"] += 1

    for topic, ts in sorted(topic_stats.items()):
        pct_t = int(ts["mastered"] / ts["total"] * 100)
        st.markdown(
            f"**{topic}** — {ts['mastered']}/{ts['total']} mastered &nbsp;"
            f"{'🔴 ' + str(ts['to_review']) + ' to review' if ts['to_review'] else ''}"
        )
        st.progress(pct_t)
