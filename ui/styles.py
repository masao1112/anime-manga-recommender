"""Design tokens and minimal editorial CSS for the discovery interface."""

from __future__ import annotations

import streamlit as st


APP_CSS = """
<style>
/* Hide Streamlit's default top bar so it never occludes our custom header */
header[data-testid="stHeader"] {
    display: none !important;
}
#MainMenu, footer, [data-testid="stDeployButton"] {
    display: none !important;
}

/* Layout spacing & editorial canvas */
.block-container {
    padding-top: 1.25rem !important;
    padding-bottom: 2.5rem !important;
    padding-left: 2rem !important;
    padding-right: 2rem !important;
    max-width: 1460px !important;
}

/* Compact brand header */
.brand-wrap {
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 2px;
    padding-top: 1px;
}
.brand-title {
    font-size: 1.32rem;
    font-weight: 700;
    letter-spacing: -0.02em;
    color: #F3F5F8;
    line-height: 1.15;
    white-space: nowrap;
}
.brand-sub {
    font-size: 0.77rem;
    color: #8D96A9;
    line-height: 1.2;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

/* Section headers */
.section-head {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 12px;
    margin: 0.65rem 0 0.5rem 0;
    padding-bottom: 0.35rem;
    border-bottom: 1px solid rgba(255, 255, 255, 0.07);
}
.section-head h3 {
    margin: 0 !important;
    padding: 0 !important;
    font-size: 1.05rem !important;
    font-weight: 650 !important;
    letter-spacing: -0.01em;
    color: #EAECEF;
}
.section-meta {
    font-size: 0.8rem;
    color: #8B95A8;
}

/* ---- Native st.pills genre filter strip ---- */
div[data-testid="stButtonGroup"] {
    padding: 0.25rem 0 0.35rem 0;
}
div[data-testid="stButtonGroup"] button {
    border-radius: 999px !important;
    font-size: 0.78rem !important;
    font-weight: 500 !important;
    padding: 0.28rem 0.85rem !important;
    min-height: 30px !important;
    height: 30px !important;
    transition: all 0.16s ease !important;
}
div[data-testid="stButtonGroup"] button[aria-checked="true"],
div[data-testid="stButtonGroup"] button[data-selected="true"] {
    background: #E5484D !important;
    border-color: #E5484D !important;
    color: #FFFFFF !important;
    font-weight: 600 !important;
}

/* Poster card (2:3 uniform ratio) */
.media-card {
    display: flex;
    flex-direction: column;
    background: #131824;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 10px 10px 0 0;
    overflow: hidden;
    transition: border-color 0.2s ease, transform 0.15s ease;
    margin-bottom: 0;
}
.media-card:hover {
    border-color: rgba(255, 255, 255, 0.24);
    transform: translateY(-2px);
}
.poster-frame {
    position: relative;
    width: 100%;
    aspect-ratio: 2 / 3;
    background: #0F131D;
    overflow: hidden;
}
.poster-frame img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
    transition: transform 0.28s ease;
}
.media-card:hover .poster-frame img {
    transform: scale(1.04);
}
.poster-gradient {
    position: absolute;
    inset: 0;
    background: linear-gradient(
        to bottom,
        rgba(11, 14, 20, 0.35) 0%,
        rgba(11, 14, 20, 0.0) 32%,
        rgba(11, 14, 20, 0.0) 60%,
        rgba(19, 24, 36, 0.92) 100%
    );
    pointer-events: none;
}
.badge-media {
    position: absolute;
    top: 7px;
    left: 7px;
    padding: 2px 7px;
    border-radius: 5px;
    font-size: 0.62rem;
    font-weight: 600;
    letter-spacing: 0.03em;
    text-transform: uppercase;
    background: rgba(11, 14, 20, 0.82);
    color: #D7DFEC;
    border: 1px solid rgba(255, 255, 255, 0.12);
    backdrop-filter: blur(6px);
    max-width: 58%;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.badge-score {
    position: absolute;
    top: 7px;
    right: 7px;
    padding: 2px 7px;
    border-radius: 5px;
    font-size: 0.67rem;
    font-weight: 700;
    background: rgba(11, 14, 20, 0.84);
    color: #F4B400;
    border: 1px solid rgba(244, 180, 0, 0.28);
    backdrop-filter: blur(6px);
    white-space: nowrap;
}
.card-body {
    padding: 0.6rem 0.68rem 0.55rem 0.68rem;
    display: flex;
    flex-direction: column;
    gap: 0.24rem;
}
.card-title {
    font-size: 0.87rem;
    font-weight: 650;
    line-height: 1.3;
    color: #EEF1F6;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
    height: 2.3rem;
}
.card-sub {
    font-size: 0.74rem;
    color: #8E98AC;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.card-tags {
    font-size: 0.72rem;
    color: #A7B1C4;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.card-reason {
    font-size: 0.72rem;
    line-height: 1.32;
    color: #9BA5B9;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
    height: 1.92rem;
    padding-top: 0.18rem;
    border-top: 1px solid rgba(255, 255, 255, 0.06);
}

/* ---- Compact taste shelf (horizontal scroll when >5) ---- */
.taste-strip-wrap {
    overflow-x: auto;
    scrollbar-width: thin;
    scrollbar-color: rgba(255,255,255,0.16) transparent;
    padding-bottom: 6px;
    margin-bottom: 0.35rem;
}
.taste-strip {
    display: flex;
    gap: 10px;
    min-width: min-content;
}
.taste-mini {
    flex: 0 0 auto;
    width: 112px;
    background: #141925;
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 9px;
    overflow: hidden;
    position: relative;
    transition: border-color 0.2s;
}
.taste-mini:hover {
    border-color: rgba(255, 255, 255, 0.24);
}
.taste-mini .poster-frame {
    aspect-ratio: 2 / 3;
}
.taste-mini-badge {
    position: absolute;
    top: 6px;
    right: 6px;
    width: 22px;
    height: 22px;
    border-radius: 50%;
    font-size: 0.72rem;
    font-weight: 700;
    display: flex;
    align-items: center;
    justify-content: center;
    backdrop-filter: blur(6px);
}
.taste-mini-badge.pos {
    background: rgba(229, 72, 77, 0.9);
    color: #FFFFFF;
}
.taste-mini-badge.neg {
    background: rgba(15, 19, 29, 0.88);
    color: #9BA5B9;
    border: 1px solid rgba(255, 255, 255, 0.18);
}
.taste-mini-title {
    font-size: 0.74rem;
    font-weight: 600;
    line-height: 1.25;
    color: #EAECEF;
    padding: 0.36rem 0.42rem 0.12rem 0.42rem;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    text-align: center;
}
.taste-mini-rating {
    font-size: 0.67rem;
    text-align: center;
    color: #8E98AC;
    padding-bottom: 0.34rem;
}
.taste-manage-title {
    font-size: 0.8rem;
    font-weight: 600;
    color: #EAECEF;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    margin-bottom: 0.25rem;
}

/* Taste-card for <=5 expanded grid */
.taste-card {
    background: #141925;
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 9px 9px 0 0;
    overflow: hidden;
}
.taste-card .poster-frame {
    aspect-ratio: 2 / 3;
}
.taste-title {
    font-size: 0.81rem;
    font-weight: 600;
    line-height: 1.28;
    color: #EAECEF;
    margin: 0.45rem 0.55rem 0.42rem 0.55rem;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
    height: 2.1rem;
}

/* Tighten vertical gap between card HTML and its footer buttons */
div[data-testid="stElementContainer"]:has(.media-card),
div[data-testid="stElementContainer"]:has(.taste-card) {
    margin-bottom: -0.55rem !important;
}

/* ---- Uniform, balanced buttons ---- */
div[data-testid="stButton"] button,
div[data-testid="stPopover"] button,
div[data-testid="stLinkButton"] a {
    border-radius: 7px !important;
    font-size: 0.78rem !important;
    font-weight: 600 !important;
    padding: 0.25rem 0.6rem !important;
    height: 36px !important;
    min-height: 36px !important;
    line-height: 1 !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
    letter-spacing: 0.01em !important;
    transition: background 0.16s ease, border-color 0.16s ease, color 0.16s ease !important;
}

/* Primary button accent */
div[data-testid="stButton"] button[kind="primary"] {
    background: #E5484D !important;
    border: 1px solid #E5484D !important;
    color: #FFFFFF !important;
}
div[data-testid="stButton"] button[kind="primary"]:hover {
    background: #CF3B40 !important;
    border-color: #CF3B40 !important;
}

/* Secondary button subtle */
div[data-testid="stButton"] button[kind="secondary"],
div[data-testid="stPopover"] button {
    background: #161C29 !important;
    border: 1px solid rgba(255, 255, 255, 0.13) !important;
    color: #D7DFEC !important;
}
div[data-testid="stButton"] button[kind="secondary"]:hover,
div[data-testid="stPopover"] button:hover {
    background: #1E2638 !important;
    border-color: rgba(255, 255, 255, 0.28) !important;
    color: #FFFFFF !important;
}

/* Distinct accent-tinted "+ Thích" CTA button (2nd column inside poster cards) */
div[data-testid="stColumn"]:has(.card-marker) div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(2) button[kind="secondary"] {
    background: rgba(229, 72, 77, 0.11) !important;
    border: 1px solid rgba(229, 72, 77, 0.42) !important;
    color: #FF878B !important;
}
div[data-testid="stColumn"]:has(.card-marker) div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(2) button[kind="secondary"]:hover {
    background: rgba(229, 72, 77, 0.24) !important;
    border-color: #E5484D !important;
    color: #FFFFFF !important;
}

/* Detail dialog styling */
.detail-meta-row {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin: 0.35rem 0 0.7rem 0;
}
.detail-chip {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 0.75rem;
    color: #CBD4E4;
    background: #1A2131;
    border: 1px solid rgba(255, 255, 255, 0.09);
}
.detail-synopsis {
    font-size: 0.9rem;
    line-height: 1.55;
    color: #D2D8E4;
    margin: 0.55rem 0 0.85rem 0;
}

/* Session badge */
.session-badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 0.73rem;
    color: #B8C1D3;
    background: rgba(255,255,255,0.04);
    border: 1px solid rgba(255,255,255,0.09);
}
.session-badge .dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: #22C55E;
}
</style>
"""


def inject_styles() -> None:
    """Inject consistent visual styling into the Streamlit page."""
    st.markdown(APP_CSS, unsafe_allow_html=True)
