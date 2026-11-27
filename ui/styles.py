"""Design tokens, vector heart styling, and mobile-first responsive CSS."""

from __future__ import annotations

import streamlit as st


# Pure vector heart SVGs (outline vs filled) encoded as CSS mask URLs
_HEART_OUTLINE_SVG = (
    "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' "
    "fill='none' stroke='black' stroke-width='2.1' stroke-linecap='round' stroke-linejoin='round'%3E"
    "%3Cpath d='M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z'/%3E"
    "%3C/svg%3E\")"
)
_HEART_FILLED_SVG = (
    "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' "
    "fill='black'%3E"
    "%3Cpath d='M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z'/%3E"
    "%3C/svg%3E\")"
)


APP_CSS = f"""
<style>
/* Hide Streamlit's default top bar so it never occludes our custom header */
header[data-testid="stHeader"] {{
    display: none !important;
}}
#MainMenu, footer, [data-testid="stDeployButton"] {{
    display: none !important;
}}

/* Layout spacing & editorial canvas */
.stMainBlockContainer,
div[data-testid="stMainBlockContainer"],
.block-container {{
    padding-top: 0.45rem !important;
    padding-bottom: 2.2rem !important;
    padding-left: 2rem !important;
    padding-right: 2rem !important;
    max-width: 1460px !important;
}}
/* Collapse invisible style/cookie-iframe containers without display:none so React CookieManager always mounts */
div[data-testid="stElementContainer"]:has(> div > style) {{
    display: none !important;
    margin: 0 !important;
    padding: 0 !important;
    height: 0 !important;
}}
.element-container:has(iframe[height="0"]),
div[data-testid="stElementContainer"]:has(iframe[height="0"]) {{
    display: block !important;
    position: absolute !important;
    width: 0 !important;
    height: 0 !important;
    min-height: 0 !important;
    opacity: 0 !important;
    overflow: hidden !important;
    pointer-events: none !important;
    margin: 0 !important;
    padding: 0 !important;
}}

/* Cookie consent banner */
.cookie-consent-card {{
    background: linear-gradient(135deg, #161D2C 0%, #131824 100%);
    border: 1px solid rgba(229, 72, 77, 0.32);
    border-radius: 10px;
    padding: 0.75rem 1rem;
    margin: 0.25rem 0 0.55rem 0;
}}
.cookie-consent-title {{
    font-size: 0.88rem;
    font-weight: 650;
    color: #F3F5F8;
    margin-bottom: 0.18rem;
}}
.cookie-consent-desc {{
    font-size: 0.77rem;
    color: #9BA5B9;
    line-height: 1.4;
}}

/* Compact brand header */
.brand-wrap {{
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 2px;
    padding-top: 1px;
}}
.brand-title {{
    font-size: 1.3rem;
    font-weight: 700;
    letter-spacing: -0.02em;
    color: #F3F5F8;
    line-height: 1.15;
    white-space: nowrap;
}}
.brand-sub {{
    font-size: 0.76rem;
    color: #8D96A9;
    line-height: 1.2;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}}

/* Section headers */
.section-head {{
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 10px;
    margin: 0.65rem 0 0.5rem 0;
    padding-bottom: 0.35rem;
    border-bottom: 1px solid rgba(255, 255, 255, 0.07);
}}
.section-head h3 {{
    margin: 0 !important;
    padding: 0 !important;
    font-size: 1.04rem !important;
    font-weight: 650 !important;
    letter-spacing: -0.01em;
    color: #EAECEF;
}}
.section-meta {{
    font-size: 0.78rem;
    color: #8B95A8;
}}

/* ---- Native st.pills genre filter strip ---- */
div[data-testid="stButtonGroup"] {{
    padding: 0.25rem 0 0.35rem 0;
}}
div[data-testid="stButtonGroup"] button {{
    border-radius: 999px !important;
    font-size: 0.77rem !important;
    font-weight: 500 !important;
    padding: 0.24rem 0.82rem !important;
    min-height: 30px !important;
    height: 30px !important;
    transition: all 0.16s ease !important;
}}
div[data-testid="stButtonGroup"] button[aria-checked="true"],
div[data-testid="stButtonGroup"] button[data-selected="true"] {{
    background: #E5484D !important;
    border-color: #E5484D !important;
    color: #FFFFFF !important;
    font-weight: 600 !important;
}}

/* ---- Unified CSS Grid for Card & Taste Galleries (5 desktop, 3 tablet, 2 mobile) ---- */
div[data-testid="stHorizontalBlock"]:has(.card-marker),
div[data-testid="stHorizontalBlock"]:has(.taste-marker) {{
    display: grid !important;
    grid-template-columns: repeat(5, minmax(0, 1fr)) !important;
    gap: 0.85rem !important;
    align-items: stretch !important;
}}
div[data-testid="stHorizontalBlock"]:has(.card-marker) > div[data-testid="stColumn"]:has(.card-marker),
div[data-testid="stHorizontalBlock"]:has(.taste-marker) > div[data-testid="stColumn"]:has(.taste-marker) {{
    width: auto !important;
    min-width: 0 !important;
    flex: none !important;
    background: #131824 !important;
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
    border-radius: 10px !important;
    overflow: visible !important;
    padding: 0 0 0.7rem 0 !important;
    transition: border-color 0.2s ease, transform 0.15s ease !important;
}}
.poster-frame.card-poster-top {{
    border-radius: 9px 9px 0 0;
    overflow: hidden;
}}
div[data-testid="stColumn"]:has(.card-marker) > div[data-testid="stVerticalBlock"],
div[data-testid="stColumn"]:has(.taste-marker) > div[data-testid="stVerticalBlock"] {{
    gap: 0.2rem !important;
}}
div[data-testid="stHorizontalBlock"]:has(.card-marker) > div[data-testid="stColumn"]:has(.card-marker):hover,
div[data-testid="stHorizontalBlock"]:has(.taste-marker) > div[data-testid="stColumn"]:has(.taste-marker):hover {{
    border-color: rgba(255, 255, 255, 0.24) !important;
    transform: translateY(-2px);
}}

/* Remove default margin gaps around marker elements */
div[data-testid="stElementContainer"]:has(.card-title-btn-marker),
div[data-testid="stElementContainer"]:has(.heart-marker),
div[data-testid="stElementContainer"]:has(.taste-rm-marker),
div[data-testid="stElementContainer"]:has(.shelf-head-marker),
div[data-testid="stElementContainer"]:has(.taste-manage-item) {{
    display: none !important;
}}

.poster-frame {{
    position: relative;
    width: 100%;
    aspect-ratio: 2 / 3;
    background: #0F131D;
    overflow: hidden;
}}
.poster-frame img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
    transition: transform 0.28s ease;
}}
div[data-testid="stColumn"]:has(.card-marker):hover .poster-frame img {{
    transform: scale(1.04);
}}
.poster-gradient {{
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
}}
.badge-media {{
    position: absolute;
    top: 7px;
    left: 7px;
    padding: 2px 6px;
    border-radius: 5px;
    font-size: 0.61rem;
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
}}
.badge-score {{
    position: absolute;
    top: 7px;
    right: 7px;
    padding: 2px 6px;
    border-radius: 5px;
    font-size: 0.66rem;
    font-weight: 700;
    background: rgba(11, 14, 20, 0.84);
    color: #F4B400;
    border: 1px solid rgba(244, 180, 0, 0.28);
    backdrop-filter: blur(6px);
    white-space: nowrap;
}}

/* ---- Card Title + Vector Heart Footer Row ---- */
div[data-testid="stColumn"]:has(.card-marker) div[data-testid="stHorizontalBlock"],
div[data-testid="stColumn"]:has(.taste-marker) div[data-testid="stHorizontalBlock"] {{
    padding: 0.35rem 0.55rem 0 0.55rem !important;
    gap: 0.2rem !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: flex-start !important;
}}

/* Clickable Title Tertiary Button */
div[data-testid="stElementContainer"]:has(.card-title-btn-marker) + div[data-testid="stElementContainer"] button {{
    background: transparent !important;
    border: none !important;
    padding: 0 !important;
    margin: 0 !important;
    min-height: 0 !important;
    height: auto !important;
    width: 100% !important;
    justify-content: flex-start !important;
    align-items: flex-start !important;
    text-align: left !important;
    color: #EEF1F6 !important;
    box-shadow: none !important;
}}
div[data-testid="stElementContainer"]:has(.card-title-btn-marker) + div[data-testid="stElementContainer"] button p {{
    font-size: 0.84rem !important;
    font-weight: 650 !important;
    line-height: 1.28 !important;
    text-align: left !important;
    margin: 0 !important;
    display: -webkit-box !important;
    -webkit-line-clamp: 2 !important;
    -webkit-box-orient: vertical !important;
    overflow: hidden !important;
    white-space: normal !important;
    min-height: 2.15rem;
}}
div[data-testid="stElementContainer"]:has(.card-title-btn-marker) + div[data-testid="stElementContainer"] button:hover {{
    color: #FF878B !important;
    background: transparent !important;
}}

/* Vector Heart Icon Button (SVG mask over tertiary button) */
div[data-testid="stElementContainer"]:has(.heart-marker) + div[data-testid="stElementContainer"] button {{
    background: transparent !important;
    border: none !important;
    padding: 0 !important;
    margin: 0 !important;
    width: 30px !important;
    min-width: 30px !important;
    height: 30px !important;
    min-height: 30px !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    border-radius: 50% !important;
    box-shadow: none !important;
    font-size: 0 !important;
    color: transparent !important;
}}
div[data-testid="stElementContainer"]:has(.heart-marker) + div[data-testid="stElementContainer"] button * {{
    display: none !important;
}}
div[data-testid="stElementContainer"]:has(.heart-marker) + div[data-testid="stElementContainer"] button::before {{
    content: "";
    display: block;
    width: 19px;
    height: 19px;
    -webkit-mask-repeat: no-repeat;
    mask-repeat: no-repeat;
    -webkit-mask-position: center;
    mask-position: center;
    -webkit-mask-size: contain;
    mask-size: contain;
    transition: transform 0.16s ease, background-color 0.16s ease;
}}
/* Unliked = crisp outline vector heart */
div[data-testid="stElementContainer"]:has(.heart-unliked) + div[data-testid="stElementContainer"] button::before {{
    -webkit-mask-image: {_HEART_OUTLINE_SVG};
    mask-image: {_HEART_OUTLINE_SVG};
    background-color: #9BA5B9;
}}
div[data-testid="stElementContainer"]:has(.heart-unliked) + div[data-testid="stElementContainer"] button:hover::before {{
    background-color: #FF878B;
    transform: scale(1.14);
}}
/* Liked = filled crimson vector heart */
div[data-testid="stElementContainer"]:has(.heart-liked) + div[data-testid="stElementContainer"] button::before {{
    -webkit-mask-image: {_HEART_FILLED_SVG};
    mask-image: {_HEART_FILLED_SVG};
    background-color: #E5484D;
}}
div[data-testid="stElementContainer"]:has(.heart-liked) + div[data-testid="stElementContainer"] button:hover::before {{
    background-color: #FF6B70;
    transform: scale(1.14);
}}
/* Disliked = muted outline vector heart */
div[data-testid="stElementContainer"]:has(.heart-disliked) + div[data-testid="stElementContainer"] button::before {{
    -webkit-mask-image: {_HEART_OUTLINE_SVG};
    mask-image: {_HEART_OUTLINE_SVG};
    background-color: #556075;
}}
div[data-testid="stElementContainer"]:has(.heart-disliked) + div[data-testid="stElementContainer"] button:hover::before {{
    -webkit-mask-image: {_HEART_FILLED_SVG};
    mask-image: {_HEART_FILLED_SVG};
    background-color: #E5484D;
    transform: scale(1.14);
}}

/* Card Metadata Footer */
.card-meta-foot {{
    padding: 0 0.55rem 0.2rem 0.55rem;
    display: flex;
    flex-direction: column;
    gap: 0.18rem;
}}
.card-sub {{
    font-size: 0.72rem;
    color: #8E98AC;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}}
.card-tags {{
    font-size: 0.70rem;
    color: #A7B1C4;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}}
.card-reason {{
    font-size: 0.70rem;
    line-height: 1.3;
    color: #9BA5B9;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
    height: 1.85rem;
    padding-top: 0.18rem;
    margin-top: 0.1rem;
    border-top: 1px solid rgba(255, 255, 255, 0.06);
}}

/* Compact remove '✕' tertiary button on taste shelf */
div[data-testid="stElementContainer"]:has(.taste-rm-marker) + div[data-testid="stElementContainer"] button {{
    background: transparent !important;
    border: none !important;
    padding: 0 !important;
    min-height: 26px !important;
    height: 26px !important;
    width: 26px !important;
    min-width: 26px !important;
    color: #8E98AC !important;
}}
div[data-testid="stElementContainer"]:has(.taste-rm-marker) + div[data-testid="stElementContainer"] button:hover {{
    color: #FF878B !important;
}}
.taste-status-line {{
    padding: 0.1rem 0.55rem 0.25rem 0.55rem;
    font-size: 0.72rem;
    font-weight: 600;
    line-height: 1.35;
}}
.taste-status-line.pos {{
    color: #FF878B;
}}
.taste-status-line.neg {{
    color: #8E98AC;
}}

/* ---- Compact taste shelf (horizontal scroll when >5) ---- */
.taste-strip-wrap {{
    overflow-x: auto;
    -webkit-overflow-scrolling: touch;
    scroll-snap-type: x mandatory;
    scrollbar-width: thin;
    scrollbar-color: rgba(255,255,255,0.22) transparent;
    padding-bottom: 6px;
    margin-bottom: 0.35rem;
}}
.taste-strip {{
    display: flex;
    gap: 10px;
    min-width: min-content;
}}
.taste-mini {{
    flex: 0 0 auto;
    width: 106px;
    scroll-snap-align: start;
    background: #141925;
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 9px;
    overflow: hidden;
    position: relative;
    transition: border-color 0.2s;
}}
.taste-mini:hover {{
    border-color: rgba(255, 255, 255, 0.24);
}}
.taste-mini .poster-frame {{
    aspect-ratio: 2 / 3;
}}
.taste-mini-badge {{
    position: absolute;
    top: 6px;
    right: 6px;
    width: 21px;
    height: 21px;
    border-radius: 50%;
    font-size: 0.68rem;
    font-weight: 700;
    display: flex;
    align-items: center;
    justify-content: center;
    backdrop-filter: blur(6px);
}}
.taste-mini-badge.pos {{
    background: rgba(229, 72, 77, 0.92);
    color: #FFFFFF;
}}
.taste-mini-badge.neg {{
    background: rgba(15, 19, 29, 0.88);
    color: #9BA5B9;
    border: 1px solid rgba(255, 255, 255, 0.18);
}}
.taste-mini-title {{
    font-size: 0.72rem;
    font-weight: 600;
    line-height: 1.25;
    color: #EAECEF;
    padding: 0.34rem 0.4rem 0.1rem 0.4rem;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    text-align: center;
}}
.taste-mini-rating {{
    font-size: 0.65rem;
    text-align: center;
    color: #8E98AC;
    padding-bottom: 0.32rem;
}}

/* ---- Standard Secondary/Primary Buttons (outside cards) ---- */
div[data-testid="stButton"] button:not([kind="tertiary"]),
div[data-testid="stPopover"] button {{
    border-radius: 7px !important;
    font-size: 0.78rem !important;
    font-weight: 600 !important;
    padding: 0.25rem 0.55rem !important;
    height: 36px !important;
    min-height: 36px !important;
    line-height: 1 !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
}}
div[data-testid="stLinkButton"] a {{
    border-radius: 7px !important;
    font-size: 0.78rem !important;
    font-weight: 600 !important;
    min-height: 36px !important;
    height: 36px !important;
}}
div[data-testid="stButton"] button[kind="primary"] {{
    background: #E5484D !important;
    border: 1px solid #E5484D !important;
    color: #FFFFFF !important;
}}
div[data-testid="stButton"] button[kind="primary"]:hover {{
    background: #CF3B40 !important;
    border-color: #CF3B40 !important;
}}
div[data-testid="stButton"] button[kind="secondary"],
div[data-testid="stPopover"] button,
div[data-testid="stLinkButton"] a {{
    background: #161C29 !important;
    border: 1px solid rgba(255, 255, 255, 0.13) !important;
    color: #D7DFEC !important;
    text-decoration: none !important;
}}
div[data-testid="stButton"] button[kind="secondary"]:hover,
div[data-testid="stPopover"] button:hover,
div[data-testid="stLinkButton"] a:hover {{
    background: #1E2638 !important;
    border-color: rgba(255, 255, 255, 0.28) !important;
    color: #FFFFFF !important;
}}

/* Detail dialog styling */
.detail-meta-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin: 0.35rem 0 0.7rem 0;
}}
.detail-chip {{
    display: inline-block;
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 0.75rem;
    color: #CBD4E4;
    background: #1A2131;
    border: 1px solid rgba(255, 255, 255, 0.09);
}}
.detail-synopsis {{
    font-size: 0.9rem;
    line-height: 1.55;
    color: #D2D8E4;
    margin: 0.55rem 0 0.85rem 0;
}}

/* Session badge */
.session-badge {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 0.73rem;
    color: #B8C1D3;
    background: rgba(255,255,255,0.04);
    border: 1px solid rgba(255,255,255,0.09);
}}
.session-badge .dot {{
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: #22C55E;
}}

/* ============================================================
   RESPONSIVE TABLET & MOBILE OPTIMIZATION
   ============================================================ */
@media (max-width: 960px) {{
    .block-container {{
        padding-left: 1rem !important;
        padding-right: 1rem !important;
    }}
    div[data-testid="stHorizontalBlock"]:has(.card-marker),
    div[data-testid="stHorizontalBlock"]:has(.taste-marker) {{
        grid-template-columns: repeat(3, minmax(0, 1fr)) !important;
        gap: 0.65rem !important;
    }}
    /* Tablet fits 3 cards per row: 4+ liked items automatically become a horizontal slider */
    div[data-testid="stHorizontalBlock"]:has(.taste-marker):has(> div[data-testid="stColumn"]:nth-child(4)) {{
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: nowrap !important;
        overflow-x: auto !important;
        -webkit-overflow-scrolling: touch;
        scroll-snap-type: x mandatory;
        gap: 0.65rem !important;
        padding-bottom: 6px !important;
        scrollbar-width: thin;
        scrollbar-color: rgba(255, 255, 255, 0.22) transparent;
    }}
    div[data-testid="stHorizontalBlock"]:has(.taste-marker):has(> div[data-testid="stColumn"]:nth-child(4)) > div[data-testid="stColumn"]:has(.taste-marker) {{
        flex: 0 0 156px !important;
        width: 156px !important;
        min-width: 156px !important;
        scroll-snap-align: start;
    }}
    div[data-testid="stHorizontalBlock"]:has(.taste-manage-item) {{
        display: grid !important;
        grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
        gap: 0.65rem !important;
    }}
    div[data-testid="stHorizontalBlock"]:has(.taste-manage-item) > div[data-testid="stColumn"] {{
        width: auto !important;
        min-width: 0 !important;
        flex: none !important;
    }}
}}

@media (max-width: 640px) {{
    .stMainBlockContainer,
    div[data-testid="stMainBlockContainer"],
    .block-container {{
        padding-top: 0.4rem !important;
        padding-left: 0.7rem !important;
        padding-right: 0.7rem !important;
        padding-bottom: 1.5rem !important;
    }}
    .brand-title {{
        font-size: 1.12rem;
    }}
    .brand-sub {{
        font-size: 0.7rem;
    }}
    .section-head {{
        flex-direction: column;
        gap: 2px;
        margin: 0.45rem 0 0.4rem 0;
    }}
    .section-head h3 {{
        font-size: 0.96rem !important;
    }}
    .section-meta {{
        font-size: 0.72rem;
    }}

    /* Force compact 2-column grid on mobile instead of giant 1-per-row cards */
    div[data-testid="stHorizontalBlock"]:has(.card-marker),
    div[data-testid="stHorizontalBlock"]:has(.taste-marker) {{
        grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
        gap: 0.55rem !important;
    }}
    /* Mobile fits 2 cards per row: 3+ liked items automatically become a horizontal slider */
    div[data-testid="stHorizontalBlock"]:has(.taste-marker):has(> div[data-testid="stColumn"]:nth-child(3)) {{
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: nowrap !important;
        overflow-x: auto !important;
        -webkit-overflow-scrolling: touch;
        scroll-snap-type: x mandatory;
        gap: 0.55rem !important;
        padding-bottom: 6px !important;
        scrollbar-width: thin;
        scrollbar-color: rgba(255, 255, 255, 0.22) transparent;
    }}
    div[data-testid="stHorizontalBlock"]:has(.taste-marker):has(> div[data-testid="stColumn"]:nth-child(3)) > div[data-testid="stColumn"]:has(.taste-marker) {{
        flex: 0 0 128px !important;
        width: 128px !important;
        min-width: 128px !important;
        scroll-snap-align: start;
    }}
    div[data-testid="stHorizontalBlock"]:has(.taste-manage-item) {{
        grid-template-columns: minmax(0, 1fr) !important;
    }}
    div[data-testid="stHorizontalBlock"]:has(.card-marker) > div[data-testid="stColumn"]:has(.card-marker),
    div[data-testid="stHorizontalBlock"]:has(.taste-marker) > div[data-testid="stColumn"]:has(.taste-marker) {{
        border-radius: 8px !important;
    }}

    /* Keep title + heart side-by-side inside each mobile card */
    div[data-testid="stColumn"]:has(.card-marker) div[data-testid="stHorizontalBlock"],
    div[data-testid="stColumn"]:has(.taste-marker) div[data-testid="stHorizontalBlock"] {{
        padding: 0.28rem 0.42rem 0 0.42rem !important;
        gap: 0.15rem !important;
    }}
    div[data-testid="stColumn"]:has(.card-marker) div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:first-child,
    div[data-testid="stColumn"]:has(.taste-marker) div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:first-child {{
        flex: 1 1 auto !important;
        width: auto !important;
        min-width: 0 !important;
    }}
    div[data-testid="stColumn"]:has(.card-marker) div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:last-child,
    div[data-testid="stColumn"]:has(.taste-marker) div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:last-child {{
        flex: 0 0 28px !important;
        width: 28px !important;
        min-width: 28px !important;
    }}

    div[data-testid="stElementContainer"]:has(.card-title-btn-marker) + div[data-testid="stElementContainer"] button p {{
        font-size: 0.77rem !important;
        line-height: 1.24 !important;
        min-height: 1.92rem;
    }}
    div[data-testid="stElementContainer"]:has(.heart-marker) + div[data-testid="stElementContainer"] button {{
        width: 26px !important;
        min-width: 26px !important;
        height: 26px !important;
        min-height: 26px !important;
    }}
    div[data-testid="stElementContainer"]:has(.heart-marker) + div[data-testid="stElementContainer"] button::before {{
        width: 17px;
        height: 17px;
    }}
    .card-meta-foot {{
        padding: 0 0.42rem;
    }}
    .card-sub, .card-tags {{
        font-size: 0.66rem;
    }}
    .card-reason {{
        font-size: 0.65rem;
        height: 1.7rem;
    }}
    .badge-media {{
        top: 5px;
        left: 5px;
        font-size: 0.56rem;
        padding: 1px 5px;
    }}
    .badge-score {{
        top: 5px;
        right: 5px;
        font-size: 0.6rem;
        padding: 1px 5px;
    }}

    /* Compact taste strip on phone */
    .taste-mini {{
        width: 82px;
    }}
    .taste-mini-title {{
        font-size: 0.66rem;
    }}
    .taste-mini-rating {{
        font-size: 0.6rem;
    }}

    /* Compact pills on phone */
    div[data-testid="stButtonGroup"] button {{
        font-size: 0.72rem !important;
        padding: 0.2rem 0.65rem !important;
        min-height: 27px !important;
        height: 27px !important;
    }}

    /* Keep taste shelf header + Xóa hết side-by-side without horizontal overflow */
    div[data-testid="stHorizontalBlock"]:has(.shelf-head-marker) {{
        flex-direction: row !important;
        flex-wrap: nowrap !important;
        align-items: center !important;
        gap: 0.45rem !important;
    }}
    div[data-testid="stHorizontalBlock"]:has(.shelf-head-marker) > div[data-testid="stColumn"]:first-child {{
        flex: 1 1 0% !important;
        width: auto !important;
        min-width: 0 !important;
    }}
    div[data-testid="stHorizontalBlock"]:has(.shelf-head-marker) > div[data-testid="stColumn"]:last-child {{
        flex: 0 0 84px !important;
        width: 84px !important;
        min-width: 84px !important;
        max-width: 84px !important;
    }}

    /* Mobile 2-row header: [Brand | Cài đặt] then [Search | ✕] */
    div[data-testid="stHorizontalBlock"]:has(.brand-wrap) {{
        flex-direction: row !important;
        flex-wrap: wrap !important;
        gap: 0.45rem !important;
        align-items: center !important;
    }}
    div[data-testid="stHorizontalBlock"]:has(.brand-wrap) > div[data-testid="stColumn"]:nth-child(1) {{
        order: 1;
        flex: 1 1 0% !important;
        width: auto !important;
        min-width: 0 !important;
    }}
    div[data-testid="stHorizontalBlock"]:has(.brand-wrap) > div[data-testid="stColumn"]:nth-child(4) {{
        order: 2;
        flex: 0 0 96px !important;
        width: 96px !important;
        min-width: 96px !important;
        max-width: 96px !important;
    }}
    div[data-testid="stHorizontalBlock"]:has(.brand-wrap) > div[data-testid="stColumn"]:nth-child(2) {{
        order: 3;
        flex: 1 1 calc(100% - 48px) !important;
        width: auto !important;
        min-width: 180px !important;
    }}
    div[data-testid="stHorizontalBlock"]:has(.brand-wrap) > div[data-testid="stColumn"]:nth-child(3) {{
        order: 4;
        flex: 0 0 38px !important;
        width: 38px !important;
        min-width: 38px !important;
        max-width: 38px !important;
    }}
    div[data-testid="stHorizontalBlock"]:has(.brand-wrap) > div[data-testid="stColumn"]:nth-child(3):has(div[data-testid="stVerticalBlock"]:empty) {{
        display: none !important;
    }}
}}
</style>
"""


def inject_styles() -> None:
    """Inject consistent visual styling into the Streamlit page."""
    st.markdown(APP_CSS, unsafe_allow_html=True)
