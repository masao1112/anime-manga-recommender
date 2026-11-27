"""Reusable content-first UI components optimized for desktop and mobile."""

from __future__ import annotations

from html import escape
import re
from typing import Any, Callable, Mapping

import pandas as pd
import streamlit as st

from services.image_service import ImageResolution, build_placeholder_data_uri
from services.recommender_service import get_related_items


RATING_LABELS: dict[int, str] = {
    1: "Thích",
    -1: "Không thích",
}

RATING_ICONS: dict[int, str] = {
    1: "♥",
    -1: "✕",
}

FORMAT_LABELS: dict[str, str] = {
    "tv": "TV",
    "movie": "Movie",
    "ova": "OVA",
    "ona": "ONA",
    "special": "Special",
    "music": "Music",
    "manga": "Manga",
    "light_novel": "Light Novel",
    "novel": "Novel",
    "one_shot": "One-shot",
    "manhwa": "Manhwa",
    "manhua": "Manhua",
    "doujinshi": "Doujinshi",
}

_MD_ESCAPE_RE = re.compile(r"([\\*_`~\[\]$<>])")


def _safe_btn_label(text: str, max_len: int = 44) -> str:
    """Truncate long titles consistently and escape Streamlit button markdown."""
    clean = " ".join(text.split())
    if len(clean) > max_len:
        clean = clean[: max_len - 1].rstrip() + "…"
    return _MD_ESCAPE_RE.sub(r"\\\1", clean)


def _normalize_rating(val: float | int | None) -> int:
    if val is None:
        return 1
    return -1 if float(val) < 0 else 1


def format_subtitle(row: Mapping[str, Any], extra: Mapping[str, str] | None = None) -> str:
    """Build concise single-line metadata such as '2009 · TV · 64 tập'."""
    parts: list[str] = []
    if extra and extra.get("year"):
        parts.append(extra["year"])
    raw_type = str(row.get("type") or "").strip().lower()
    if raw_type and raw_type != "nan":
        parts.append(FORMAT_LABELS.get(raw_type, raw_type.replace("_", " ").title()))

    media = str(row.get("media") or "").lower()
    if media == "anime":
        eps = row.get("episodes")
        if pd.notna(eps) and float(eps) > 0:
            parts.append(f"{int(float(eps))} tập")
    elif media == "manga":
        chaps = row.get("chapters")
        vols = row.get("volumes")
        if pd.notna(chaps) and float(chaps) > 0:
            parts.append(f"{int(float(chaps))} chương")
        elif pd.notna(vols) and float(vols) > 0:
            parts.append(f"{int(float(vols))} tập")

    return " · ".join(parts) if parts else media.title()


def render_cookie_consent_banner(
    on_accept: Callable[[], None],
    on_decline: Callable[[], None],
) -> None:
    """Render a clean cookie permission prompt so users can explicitly enable cookie persistence."""
    with st.container(border=False):
        st.markdown(
            '<div class="cookie-consent-card">'
            '<div class="cookie-consent-title">Cho phép lưu cookie trên trình duyệt?</div>'
            '<div class="cookie-consent-desc">'
            "AnimaShelf sử dụng cookie trình duyệt để tự động ghi nhớ các anime/manga bạn đã thích "
            "khi tải lại hoặc mở lại trang mà không cần đăng nhập."
            "</div>"
            "</div>",
            unsafe_allow_html=True,
        )
        c1, c2, _ = st.columns([1.45, 1.35, 3.2], gap="small")
        if c1.button("Cho phép lưu cookie", type="primary", key="consent_accept_btn", use_container_width=True):
            on_accept()
        if c2.button("Chỉ dùng tạm thời", key="consent_decline_btn", use_container_width=True):
            on_decline()


def render_section_header(title: str, subtitle: str = "") -> None:
    right = f'<span class="section-meta">{escape(subtitle)}</span>' if subtitle else ""
    st.markdown(
        f'<div class="section-head"><h3>{escape(title)}</h3>{right}</div>',
        unsafe_allow_html=True,
    )


def render_genre_chips(
    genres: list[str],
    active_genre: str,
    key_prefix: str = "genre",
) -> str:
    """Render responsive interactive genre filter pills using native st.pills."""
    default_genre = active_genre if active_genre in genres else genres[0]
    selected = st.pills(
        "Lọc theo thể loại",
        options=genres,
        default=default_genre,
        selection_mode="single",
        key=f"{key_prefix}_pills",
        label_visibility="collapsed",
        wrap=True,
    )
    return str(selected) if selected else "Tất cả"


def render_poster_html(
    row: Mapping[str, Any],
    image: ImageResolution,
) -> str:
    """Render 2:3 poster image with media & score badges."""
    title = str(row.get("title") or "Không rõ tên")
    media = str(row.get("media") or "anime").lower()
    media_label = "Anime" if media == "anime" else "Manga" if media == "manga" else media.title()
    score_val = row.get("score")
    score_badge = (
        f'<span class="badge-score">★ {float(score_val):.1f}</span>'
        if pd.notna(score_val) and float(score_val) > 0
        else ""
    )
    fallback_uri = build_placeholder_data_uri(title, media)

    return (
        '<div class="card-marker"></div>'
        '<div class="poster-frame card-poster-top">'
        f'<img src="{escape(image.url)}" alt="{escape(title)}" loading="lazy" '
        f'referrerpolicy="no-referrer" onerror="this.onerror=null;this.src=\'{fallback_uri}\';" />'
        '<div class="poster-gradient"></div>'
        f'<span class="badge-media">{escape(media_label)}</span>'
        f"{score_badge}"
        "</div>"
    )


def render_card_meta_html(
    row: Mapping[str, Any],
    extra: Mapping[str, str] | None = None,
    reason: str = "",
) -> str:
    """Render compact card metadata lines beneath the clickable title."""
    subtitle = format_subtitle(row, extra)
    genres = list(row.get("genres") or [])[:2]
    tags_text = " · ".join(genres) if genres else "Chưa phân loại"
    reason_block = f'<div class="card-reason">{escape(reason)}</div>' if reason else ""
    return (
        '<div class="card-meta-foot">'
        f'<div class="card-sub">{escape(subtitle)}</div>'
        f'<div class="card-tags">{escape(tags_text)}</div>'
        f"{reason_block}"
        "</div>"
    )


def render_card_grid(
    df: pd.DataFrame,
    images: dict[str, ImageResolution],
    extra_meta: dict[str, dict[str, str]],
    seeds: dict[str, float],
    key_prefix: str,
    columns_per_row: int = 5,
    show_reason: bool = False,
    on_open_detail: Callable[[str, str], None] | None = None,
    on_toggle_seed: Callable[[str], None] | None = None,
) -> None:
    """Render responsive poster gallery: click title for details, vector heart to toggle like."""
    if df.empty:
        return

    rows = [row for _, row in df.iterrows()]
    cols = st.columns(len(rows), gap="small")
    for col, row in zip(cols, rows):
        item_key = str(row["key"])
        title = str(row.get("title") or "Không rõ tên")
        image = images.get(item_key) or ImageResolution(
            url=build_placeholder_data_uri(title, str(row.get("media") or "anime")),
            source="placeholder",
            is_placeholder=True,
        )
        reason = str(row.get("reason") or "") if show_reason else ""
        seed_val = seeds.get(item_key)
        if seed_val is None:
            heart_state = "unliked"
            heart_help = "Thêm vào yêu thích"
        elif float(seed_val) > 0:
            heart_state = "liked"
            heart_help = "Bỏ thích"
        else:
            heart_state = "disliked"
            heart_help = "Chuyển sang Thích"

        with col:
            st.markdown(render_poster_html(row, image), unsafe_allow_html=True)

            t_col, h_col = st.columns([4.4, 1.1], gap="small", vertical_alignment="top")
            with t_col:
                st.markdown('<div class="card-title-btn-marker"></div>', unsafe_allow_html=True)
                if st.button(
                    _safe_btn_label(title),
                    key=f"{key_prefix}_title_{item_key}",
                    type="tertiary",
                    help=f"Xem chi tiết: {title}",
                    use_container_width=True,
                ):
                    if on_open_detail:
                        on_open_detail(item_key, reason)
            with h_col:
                st.markdown(
                    f'<div class="heart-marker heart-{heart_state}"></div>',
                    unsafe_allow_html=True,
                )
                if st.button(
                    "♥" if heart_state == "liked" else "♡",
                    key=f"{key_prefix}_heart_{item_key}",
                    type="tertiary",
                    help=heart_help,
                    use_container_width=True,
                ):
                    if on_toggle_seed:
                        on_toggle_seed(item_key)

            st.markdown(
                render_card_meta_html(row, extra_meta.get(item_key), reason=reason),
                unsafe_allow_html=True,
            )


def render_taste_shelf(
    recommender: Any,
    seeds: dict[str, float],
    images: dict[str, ImageResolution],
    extra_meta: dict[str, dict[str, str]],
    on_open_detail: Callable[[str, str], None],
    on_update_rating: Callable[[str, int], None],
    on_remove_seed: Callable[[str], None],
    on_clear_all: Callable[[], None],
) -> None:
    """Render compact taste shelf — mini cards for <=5, horizontal strip for >5."""
    keys = [k for k in seeds.keys() if k in recommender.by_key]
    n = len(keys)
    if n == 0:
        return

    liked_n = sum(1 for k in keys if seeds[k] > 0)
    disliked_n = n - liked_n
    summary = f"{n} tác phẩm"
    if disliked_n > 0:
        summary += f" · {liked_n} thích · {disliked_n} không thích"

    head_left, head_right = st.columns([6.2, 1.0], gap="small", vertical_alignment="center")
    with head_left:
        st.markdown('<div class="shelf-head-marker"></div>', unsafe_allow_html=True)
        render_section_header("Hồ sơ sở thích", summary)
    with head_right:
        if st.button("Xóa hết", key="clear_all_seeds", use_container_width=True):
            on_clear_all()

    if n > 5:
        cards_html: list[str] = []
        for item_key in keys:
            idx = recommender.by_key[item_key]
            row = recommender.items.iloc[idx]
            title = str(row["title"])
            media = str(row["media"])
            media_label = "Anime" if media == "anime" else "Manga"
            image = images.get(item_key) or ImageResolution(
                url=build_placeholder_data_uri(title, media),
                source="placeholder",
                is_placeholder=True,
            )
            fallback_uri = build_placeholder_data_uri(title, media)
            rating_val = _normalize_rating(seeds[item_key])
            rating_icon = RATING_ICONS[rating_val]
            rating_cls = "pos" if rating_val > 0 else "neg"

            cards_html.append(
                '<div class="taste-mini">'
                '<div class="poster-frame">'
                f'<img src="{escape(image.url)}" alt="{escape(title)}" loading="lazy" '
                f'referrerpolicy="no-referrer" onerror="this.onerror=null;this.src=\'{fallback_uri}\';" />'
                '<div class="poster-gradient"></div>'
                f'<span class="badge-media">{escape(media_label)}</span>'
                f'<span class="taste-mini-badge {rating_cls}">{rating_icon}</span>'
                "</div>"
                f'<div class="taste-mini-title" title="{escape(title)}">{escape(title)}</div>'
                f'<div class="taste-mini-rating">{escape(RATING_LABELS[rating_val])}</div>'
                "</div>"
            )

        st.markdown(
            '<div class="taste-strip-wrap"><div class="taste-strip">'
            + "".join(cards_html)
            + "</div></div>",
            unsafe_allow_html=True,
        )

        with st.expander(f"Chỉnh sửa & xem chi tiết {n} tác phẩm", expanded=False):
            per_row = 5
            for start in range(0, len(keys), per_row):
                cols = st.columns(per_row, gap="small")
                for col, item_key in zip(cols, keys[start : start + per_row]):
                    idx = recommender.by_key[item_key]
                    row = recommender.items.iloc[idx]
                    title = str(row["title"])
                    current_val = _normalize_rating(seeds[item_key])
                    with col:
                        st.markdown('<div class="taste-manage-item"></div>', unsafe_allow_html=True)
                        t_c, d_c = st.columns([4.2, 1.0], gap="small", vertical_alignment="center")
                        with t_c:
                            st.markdown('<div class="card-title-btn-marker"></div>', unsafe_allow_html=True)
                            if st.button(
                                _safe_btn_label(title, max_len=28),
                                key=f"taste_m_title_{item_key}",
                                type="tertiary",
                                help=f"Xem chi tiết: {title}",
                                use_container_width=True,
                            ):
                                on_open_detail(item_key, "")
                        with d_c:
                            if st.button("✕", key=f"taste_del_{item_key}", type="tertiary", help="Bỏ khỏi hồ sơ", use_container_width=True):
                                on_remove_seed(item_key)
                        selected_val = st.segmented_control(
                            "Đánh giá",
                            options=[1, -1],
                            default=current_val,
                            format_func=lambda x: RATING_LABELS[x],
                            key=f"taste_rate_{item_key}",
                            label_visibility="collapsed",
                        )
                        if selected_val is not None and selected_val != current_val:
                            on_update_rating(item_key, int(selected_val))
    else:
        # Compact CSS-grid cards for <=5 items (5 cols desktop, 3 tablet, 2 mobile)
        cols = st.columns(len(keys), gap="small")
        for col, item_key in zip(cols, keys):
            idx = recommender.by_key[item_key]
            row = recommender.items.iloc[idx]
            title = str(row["title"])
            media = str(row["media"])
            image = images.get(item_key) or ImageResolution(
                url=build_placeholder_data_uri(title, media),
                source="placeholder",
                is_placeholder=True,
            )
            fallback_uri = build_placeholder_data_uri(title, media)
            media_label = "Anime" if media == "anime" else "Manga"
            year_txt = (extra_meta.get(item_key) or {}).get("year", "")
            badge_text = f"{media_label} · {year_txt}" if year_txt else media_label
            current_val = _normalize_rating(seeds[item_key])
            state_cls = "pos" if current_val > 0 else "neg"
            state_icon = RATING_ICONS[current_val]

            with col:
                st.markdown(
                    '<div class="taste-marker"></div>'
                    '<div class="poster-frame card-poster-top">'
                    f'<img src="{escape(image.url)}" alt="{escape(title)}" loading="lazy" '
                    f'referrerpolicy="no-referrer" onerror="this.onerror=null;this.src=\'{fallback_uri}\';" />'
                    '<div class="poster-gradient"></div>'
                    f'<span class="badge-media">{escape(badge_text)}</span>'
                    f'<span class="taste-mini-badge {state_cls}">{state_icon}</span>'
                    "</div>",
                    unsafe_allow_html=True,
                )
                t_col, rm_col = st.columns([4.2, 1.0], gap="small", vertical_alignment="top")
                with t_col:
                    st.markdown('<div class="card-title-btn-marker"></div>', unsafe_allow_html=True)
                    if st.button(
                        _safe_btn_label(title, max_len=36),
                        key=f"taste_det_{item_key}",
                        type="tertiary",
                        help=f"Xem chi tiết & đổi Thích/Không thích: {title}",
                        use_container_width=True,
                    ):
                        on_open_detail(item_key, "")
                with rm_col:
                    st.markdown('<div class="taste-rm-marker"></div>', unsafe_allow_html=True)
                    if st.button("✕", key=f"taste_del_{item_key}", type="tertiary", help="Bỏ khỏi hồ sơ", use_container_width=True):
                        on_remove_seed(item_key)
                st.markdown(
                    f'<div class="taste-status-line {state_cls}">{escape(RATING_LABELS[current_val])}</div>',
                    unsafe_allow_html=True,
                )


@st.dialog("Chi tiết tác phẩm", width="large")
def show_work_detail_dialog(
    recommender: Any,
    item_key: str,
    image: ImageResolution,
    extra_meta: dict[str, dict[str, str]],
    seeds: dict[str, float],
    reason: str = "",
    sfw_only: bool = True,
) -> None:
    """Display work details, cross-media links, and binary Thích / Không thích control."""
    idx = recommender.by_key.get(item_key)
    if idx is None:
        st.warning("Không tìm thấy tác phẩm trong catalog.")
        return

    row = recommender.items.iloc[idx]
    title = str(row["title"])
    media = str(row["media"])
    extra = extra_meta.get(item_key, {})
    fallback_uri = build_placeholder_data_uri(title, media)

    left, right = st.columns([1.2, 2.0], gap="large")
    with left:
        st.markdown(
            '<div class="poster-frame" style="border-radius:10px;border:1px solid rgba(255,255,255,0.1);">'
            f'<img src="{escape(image.url)}" alt="{escape(title)}" referrerpolicy="no-referrer" '
            f'onerror="this.onerror=null;this.src=\'{fallback_uri}\';" />'
            "</div>",
            unsafe_allow_html=True,
        )
        st.write("")
        current = seeds.get(item_key)
        current_norm = _normalize_rating(current) if current is not None else 1
        rating_choice = st.segmented_control(
            "Trạng thái sở thích",
            options=[1, -1],
            default=current_norm,
            format_func=lambda x: f"{RATING_ICONS[x]} {RATING_LABELS[x]}",
            key=f"dlg_rate_{item_key}",
            width="stretch",
        )
        chosen_val = int(rating_choice) if rating_choice is not None else current_norm
        btn_col1, btn_col2 = st.columns(2, gap="small")
        save_label = "Cập nhật" if item_key in seeds else "Lưu"
        if btn_col1.button(save_label, type="primary", key=f"dlg_save_{item_key}", use_container_width=True):
            st.session_state.seeds[item_key] = float(chosen_val)
            st.rerun()
        if item_key in seeds:
            if btn_col2.button("Bỏ chọn", key=f"dlg_rm_{item_key}", use_container_width=True):
                del st.session_state.seeds[item_key]
                st.rerun()
        else:
            if btn_col2.button("Tương tự", key=f"dlg_sim_{item_key}", use_container_width=True):
                st.session_state.seeds = {item_key: 1.0}
                st.rerun()

        url = row.get("url")
        if isinstance(url, str) and url.startswith("https://"):
            st.link_button("Mở trên MyAnimeList", url, use_container_width=True)

    with right:
        st.markdown(f"### {title}")
        alt_titles = [
            t.strip()
            for t in (row.get("title_english"), row.get("title_japanese"))
            if isinstance(t, str) and t.strip() and t.strip() != title
        ]
        if alt_titles:
            st.caption(" · ".join(alt_titles))

        subtitle = format_subtitle(row, extra)
        score_val = row.get("score")
        scored_by = int(row.get("scored_by") or 0)
        score_str = f"★ {float(score_val):.2f} ({scored_by:,} lượt chấm)" if pd.notna(score_val) and float(score_val) > 0 else "Chưa có điểm"
        st.markdown(f"**{subtitle}** · {score_str}")
        if extra.get("creator"):
            creator_label = "Studio" if media == "anime" else "Tác giả"
            st.caption(f"{creator_label}: {extra['creator']}")

        if reason:
            st.info(f"Lý do đề xuất: {reason}")

        tags = list(row.get("genres") or []) + list(row.get("themes") or []) + list(row.get("demographics") or [])
        if tags:
            chips = "".join(f'<span class="detail-chip">{escape(t)}</span>' for t in tags[:10])
            st.markdown(f'<div class="detail-meta-row">{chips}</div>', unsafe_allow_html=True)

        synopsis = str(row.get("synopsis") or "").strip()
        if synopsis:
            st.markdown(f'<div class="detail-synopsis">{escape(synopsis)}</div>', unsafe_allow_html=True)
        else:
            st.caption("Chưa có tóm tắt nội dung trong dữ liệu.")

        related = get_related_items(recommender, item_key, sfw_only=sfw_only, limit=4)
        if not related.empty:
            st.markdown("**Liên kết Anime – Manga cùng tên**")
            for _, rel_row in related.iterrows():
                rel_key = str(rel_row["key"])
                rel_media = "Anime" if rel_row["media"] == "anime" else "Manga"
                r1, r2 = st.columns([4, 1.5], vertical_alignment="center")
                r1.write(f"{rel_row['title']} ({rel_media})")
                if rel_key in seeds:
                    r2.caption("♥ Đã thích" if seeds[rel_key] > 0 else "✕ Không thích")
                elif r2.button("♡ Thích", key=f"dlg_rel_{item_key}_{rel_key}", use_container_width=True):
                    st.session_state.seeds[rel_key] = 1.0
                    st.rerun()
