"""Reusable content-first UI components for discovery, search, taste shelf, and detail view."""

from __future__ import annotations

from html import escape
from typing import Any, Callable, Mapping

import pandas as pd
import streamlit as st

from services.image_service import ImageResolution, build_placeholder_data_uri
from services.recommender_service import get_related_items


RATING_LABELS: dict[int, str] = {
    2: "Rất thích",
    1: "Thích",
    -1: "Không thích",
    -2: "Rất không thích",
}

RATING_ICONS: dict[int, str] = {
    2: "♥",
    1: "♡",
    -1: "↓",
    -2: "✕",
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


def render_poster_card_html(
    row: Mapping[str, Any],
    image: ImageResolution,
    extra: Mapping[str, str] | None = None,
    reason: str = "",
) -> str:
    """Generate clean, uniform 2:3 poster card HTML with lazy loading and client-side SVG fallback."""
    title = str(row.get("title") or "Không rõ tên")
    media = str(row.get("media") or "anime").lower()
    media_label = "Anime" if media == "anime" else "Manga" if media == "manga" else media.title()
    score_val = row.get("score")
    score_badge = (
        f'<span class="badge-score">★ {float(score_val):.1f}</span>'
        if pd.notna(score_val) and float(score_val) > 0
        else ""
    )
    subtitle = format_subtitle(row, extra)
    genres = list(row.get("genres") or [])[:2]
    tags_text = " · ".join(genres) if genres else "Chưa phân loại"
    fallback_uri = build_placeholder_data_uri(title, media)
    reason_block = f'<div class="card-reason">{escape(reason)}</div>' if reason else ""

    return (
        '<div class="media-card">'
        '<div class="poster-frame">'
        f'<img src="{escape(image.url)}" alt="{escape(title)}" loading="lazy" '
        f'referrerpolicy="no-referrer" onerror="this.onerror=null;this.src=\'{fallback_uri}\';" />'
        '<div class="poster-gradient"></div>'
        f'<span class="badge-media">{escape(media_label)}</span>'
        f"{score_badge}"
        "</div>"
        '<div class="card-body">'
        f'<div class="card-title" title="{escape(title)}">{escape(title)}</div>'
        f'<div class="card-sub">{escape(subtitle)}</div>'
        f'<div class="card-tags">{escape(tags_text)}</div>'
        f"{reason_block}"
        "</div>"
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
    """Render a responsive multi-column gallery of poster cards with uniform 50/50 actions."""
    if df.empty:
        return

    rows = [row for _, row in df.iterrows()]
    for start in range(0, len(rows), columns_per_row):
        cols = st.columns(columns_per_row, gap="medium")
        chunk = rows[start : start + columns_per_row]
        for col, row in zip(cols, chunk):
            item_key = str(row["key"])
            image = images.get(item_key) or ImageResolution(
                url=build_placeholder_data_uri(str(row.get("title") or ""), str(row.get("media") or "anime")),
                source="placeholder",
                is_placeholder=True,
            )
            reason = str(row.get("reason") or "") if show_reason else ""
            with col:
                st.markdown(
                    '<div class="card-marker"></div>'
                    + render_poster_card_html(row, image, extra_meta.get(item_key), reason=reason),
                    unsafe_allow_html=True,
                )
                in_seeds = item_key in seeds
                c1, c2 = st.columns(2, gap="small")
                if c1.button("Chi tiết", key=f"{key_prefix}_detail_{item_key}", use_container_width=True):
                    if on_open_detail:
                        on_open_detail(item_key, reason)
                like_label = "✓ Đã thích" if in_seeds else "+ Thích"
                like_type = "primary" if in_seeds else "secondary"
                if c2.button(
                    like_label,
                    key=f"{key_prefix}_seed_{item_key}",
                    type=like_type,
                    use_container_width=True,
                ):
                    if on_toggle_seed:
                        on_toggle_seed(item_key)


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
    """Render taste shelf — compact horizontal strip for >5 items, 5-col grid for ≤5."""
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
            rating_val = int(seeds[item_key])
            rating_icon = RATING_ICONS.get(rating_val, "♡")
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
                f'<div class="taste-mini-rating">{escape(RATING_LABELS.get(rating_val, ""))}</div>'
                "</div>"
            )

        st.markdown(
            '<div class="taste-strip-wrap"><div class="taste-strip">'
            + "".join(cards_html)
            + "</div></div>",
            unsafe_allow_html=True,
        )

        with st.expander(f"Quản lý & chỉnh sửa {n} tác phẩm đã chọn", expanded=False):
            per_row = 5
            for start in range(0, len(keys), per_row):
                cols = st.columns(per_row, gap="small")
                for col, item_key in zip(cols, keys[start : start + per_row]):
                    idx = recommender.by_key[item_key]
                    row = recommender.items.iloc[idx]
                    with col:
                        st.markdown(
                            f'<div class="taste-manage-title" title="{escape(str(row["title"]))}">'
                            f'{escape(str(row["title"]))}</div>',
                            unsafe_allow_html=True,
                        )
                        current_val = int(seeds[item_key])
                        selected_val = st.selectbox(
                            "Đánh giá",
                            options=[2, 1, -1, -2],
                            index=[2, 1, -1, -2].index(current_val) if current_val in (2, 1, -1, -2) else 1,
                            format_func=lambda x: RATING_LABELS[x],
                            key=f"taste_rate_{item_key}",
                            label_visibility="collapsed",
                        )
                        if selected_val != current_val:
                            on_update_rating(item_key, selected_val)
                        b1, b2 = st.columns([2, 1], gap="small")
                        if b1.button("Chi tiết", key=f"taste_det_{item_key}", use_container_width=True):
                            on_open_detail(item_key, "")
                        if b2.button("✕", key=f"taste_del_{item_key}", help="Bỏ khỏi hồ sơ", use_container_width=True):
                            on_remove_seed(item_key)
    else:
        # Always render a 5-column grid so 1-4 cards keep consistent 1/5th width
        cols = st.columns(5, gap="small")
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

            with col:
                st.markdown(
                    '<div class="taste-card">'
                    '<div class="poster-frame">'
                    f'<img src="{escape(image.url)}" alt="{escape(title)}" loading="lazy" '
                    f'referrerpolicy="no-referrer" onerror="this.onerror=null;this.src=\'{fallback_uri}\';" />'
                    '<div class="poster-gradient"></div>'
                    f'<span class="badge-media">{escape(badge_text)}</span>'
                    "</div>"
                    f'<div class="taste-title" title="{escape(title)}">{escape(title)}</div>'
                    "</div>",
                    unsafe_allow_html=True,
                )
                current_val = int(seeds[item_key])
                selected_val = st.selectbox(
                    "Đánh giá",
                    options=[2, 1, -1, -2],
                    index=[2, 1, -1, -2].index(current_val) if current_val in (2, 1, -1, -2) else 1,
                    format_func=lambda x: RATING_LABELS[x],
                    key=f"taste_rate_{item_key}",
                    label_visibility="collapsed",
                )
                if selected_val != current_val:
                    on_update_rating(item_key, selected_val)

                c1, c2 = st.columns([2, 1], gap="small")
                if c1.button("Chi tiết", key=f"taste_det_{item_key}", use_container_width=True):
                    on_open_detail(item_key, "")
                if c2.button("✕", key=f"taste_del_{item_key}", help="Bỏ", use_container_width=True):
                    on_remove_seed(item_key)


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
    """Display rich work details, cross-media counterpart, and direct taste actions."""
    idx = recommender.by_key.get(item_key)
    if idx is None:
        st.warning("Không tìm thấy tác phẩm trong catalog.")
        return

    row = recommender.items.iloc[idx]
    title = str(row["title"])
    media = str(row["media"])
    extra = extra_meta.get(item_key, {})
    fallback_uri = build_placeholder_data_uri(title, media)

    left, right = st.columns([1.15, 2.1], gap="large")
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
        rating_choice = st.radio(
            "Mức độ yêu thích của bạn",
            options=[2, 1, -1, -2],
            index=[2, 1, -1, -2].index(int(current)) if current in (2, 1, -1, -2) else 1,
            format_func=lambda x: RATING_LABELS[x],
            key=f"dlg_radio_{item_key}",
        )
        btn_col1, btn_col2 = st.columns(2, gap="small")
        save_label = "Cập nhật" if item_key in seeds else "Lưu sở thích"
        if btn_col1.button(save_label, type="primary", key=f"dlg_save_{item_key}", use_container_width=True):
            st.session_state.seeds[item_key] = float(rating_choice)
            st.rerun()
        if item_key in seeds:
            if btn_col2.button("Bỏ chọn", key=f"dlg_rm_{item_key}", use_container_width=True):
                del st.session_state.seeds[item_key]
                st.rerun()
        else:
            if btn_col2.button("Tương tự", key=f"dlg_sim_{item_key}", use_container_width=True):
                st.session_state.seeds = {item_key: 2.0}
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
                    r2.caption("Đã chọn")
                elif r2.button("+ Thích", key=f"dlg_rel_{item_key}_{rel_key}", use_container_width=True):
                    st.session_state.seeds[rel_key] = 1.0
                    st.rerun()
