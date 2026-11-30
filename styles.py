import streamlit as st


def apply_custom_css(dark_mode=False):
    """Apply soft blue-purple responsive theme for Light or Dark mode."""
    if dark_mode:
        bg_main = "#0f1021"
        bg_sidebar = "#161830"
        bg_card = "#1d203e"
        border_col = "#313663"
        text_primary = "#f1f3ff"
        text_muted = "#a5add6"
        accent = "#8b7cf6"
        accent_soft = "rgba(139, 124, 246, 0.16)"
    else:
        bg_main = "#f4f6ff"
        bg_sidebar = "#ebefff"
        bg_card = "#ffffff"
        border_col = "#dce1fa"
        text_primary = "#1b1e38"
        text_muted = "#5b618a"
        accent = "#635bff"
        accent_soft = "rgba(99, 91, 255, 0.12)"

    st.markdown(
        f"""
        <style>
        .stApp {{
            background-color: {bg_main};
            color: {text_primary};
        }}
        section[data-testid="stSidebar"] {{
            background-color: {bg_sidebar};
            border-right: 1px solid {border_col};
        }}
        .ff-card {{
            background: {bg_card};
            border: 1px solid {border_col};
            border-radius: 16px;
            padding: 1.1rem 1.25rem;
            margin-bottom: 0.9rem;
            box-shadow: 0 4px 16px rgba(60, 55, 140, 0.06);
        }}
        .ff-hero {{
            background: linear-gradient(135deg, #5b6cf9 0%, #8b5cf6 100%);
            color: #ffffff;
            border-radius: 20px;
            padding: 1.5rem 1.75rem;
            margin-bottom: 1.2rem;
            box-shadow: 0 10px 25px rgba(99, 91, 255, 0.25);
        }}
        .ff-hero h1, .ff-hero h2, .ff-hero p {{
            color: #ffffff !important;
            margin: 0;
        }}
        .ff-metric-label {{
            font-size: 0.82rem;
            color: {text_muted};
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }}
        .ff-metric-value {{
            font-size: 1.75rem;
            font-weight: 700;
            color: {accent};
            margin-top: 0.2rem;
        }}
        .ff-badge {{
            display: inline-block;
            padding: 0.2rem 0.65rem;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
            background: {accent_soft};
            color: {accent};
        }}
        .ff-ring-wrap {{
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            padding: 0.8rem;
        }}
        .ff-ring {{
            width: 120px;
            height: 120px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 700;
            font-size: 1.25rem;
            color: {text_primary};
        }}
        .stButton > button {{
            border-radius: 10px;
            font-weight: 600;
            border: 1px solid {border_col};
            transition: all 0.2s ease;
        }}
        .stButton > button[kind="primary"] {{
            background: linear-gradient(135deg, #5b6cf9 0%, #7c5dfa 100%);
            color: #ffffff;
            border: none;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_progress_ring(percentage, label, dark_mode=False):
    """Render a circular CSS conic-gradient progress ring."""
    pct = max(0, min(100, int(round(percentage))))
    track = "#2d325a" if dark_mode else "#e2e6fc"
    inner = "#1d203e" if dark_mode else "#ffffff"
    st.markdown(
        f"""
        <div class="ff-ring-wrap">
            <div class="ff-ring" style="background: radial-gradient(closest-side, {inner} 76%, transparent 77% 100%), conic-gradient(#7c5dfa {pct}%, {track} 0);">
                {pct}%
            </div>
            <div style="margin-top:0.5rem; font-weight:600; font-size:0.9rem;">{label}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )