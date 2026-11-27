"""Run with: python -m streamlit run anime_manga_recommender/app.py"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
import streamlit as st

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from core import Recommender, find_catalog_files, load_catalog  # noqa: E402
from services.image_service import ImageResolution, ImageService  # noqa: E402
from services.recommender_service import (  # noqa: E402
    METHOD_BY_KEY,
    METHOD_SPECS,
    compare_methods,
    explain_empty_recommendation,
    explore_items,
    get_top_genres,
    load_evaluation_reports,
    load_extra_metadata,
    recommend_items,
    search_items,
)
from services.session_persistence import (  # noqa: E402
    auto_save_on_change,
    get_cookie_manager,
    request_clear_profile,
    request_set_consent,
    restore_session_from_cookie,
)
from ui.components import (  # noqa: E402
    render_card_grid,
    render_cookie_consent_banner,
    render_genre_chips,
    render_section_header,
    render_taste_shelf,
    show_work_detail_dialog,
)
from ui.styles import inject_styles  # noqa: E402


MODEL_PATH = HERE / "models/collaborative.joblib"
INDEX_PATH = HERE / "models/catalog_index.joblib"
REPORTS_DIR = HERE / "reports"

MEDIA_OPTIONS = {"both": "Tất cả", "anime": "Anime", "manga": "Manga"}


@st.cache_resource(show_spinner="Đang tải thư viện tác phẩm...")
def get_recommender(data_dir: str, model_path: str, model_mtime: float) -> Recommender:
    paths = find_catalog_files(data_dir or None)
    signature = [(media, str(path), path.stat().st_mtime_ns) for media, path in sorted(paths.items())]
    cached = joblib.load(INDEX_PATH) if INDEX_PATH.is_file() else None
    if cached is not None and cached.get("signature") == signature:
        recommender = Recommender(cached["catalog"])
        recommender.tfidf = cached["tfidf"]
        recommender.tfidf_matrix = cached["tfidf_matrix"]
        recommender.lsa_matrix = cached.get("lsa_matrix")
    else:
        recommender = Recommender(load_catalog(data_dir or None))
    if model_mtime:
        recommender.attach_cf(joblib.load(model_path))
    return recommender


@st.cache_resource(show_spinner=False)
def get_extra_metadata(data_dir: str) -> dict[str, dict[str, str]]:
    return load_extra_metadata(data_dir or None)


@st.cache_resource
def get_image_service() -> ImageService:
    return ImageService()


def _init_session_state() -> None:
    defaults: dict[str, Any] = {
        "seeds": {},
        "data_dir": "",
        "model_path": str(MODEL_PATH),
        "sfw_only": True,
        "exclude_franchise": False,
        "top_k": 15,
        "allow_external_covers": True,
        "search_query": "",
        "browse_genre": "Tất cả",
        "cookie_consent": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def _rows_for_keys(recommender: Recommender, keys: list[str]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for key in keys:
        idx = recommender.by_key.get(key)
        if idx is not None:
            rows.append(recommender.items.iloc[idx].to_dict())
    return rows


def _resolve_images_for_frames(
    image_service: ImageService,
    frames: list[pd.DataFrame],
    extra_rows: list[dict[str, Any]] | None = None,
    allow_network: bool = True,
) -> dict[str, ImageResolution]:
    items_by_key: dict[str, dict[str, Any]] = {}
    for df in frames:
        if df is None or df.empty:
            continue
        for _, row in df.iterrows():
            row_dict = row.to_dict()
            items_by_key[str(row_dict["key"])] = row_dict
    for row_dict in extra_rows or []:
        items_by_key[str(row_dict["key"])] = row_dict
    return image_service.resolve_batch(list(items_by_key.values()), allow_network=allow_network, max_network_lookups=8)


def _toggle_seed(item_key: str) -> None:
    """Toggle liked state: unliked/disliked -> liked (1.0), liked -> removed."""
    current = st.session_state.seeds.get(item_key)
    if current is not None and float(current) > 0:
        del st.session_state.seeds[item_key]
    else:
        st.session_state.seeds[item_key] = 1.0
    st.rerun()


def _update_seed_rating(item_key: str, rating: int) -> None:
    st.session_state.seeds[item_key] = float(rating)
    st.rerun()


def _remove_seed(item_key: str) -> None:
    st.session_state.seeds.pop(item_key, None)
    st.rerun()


def _clear_all_seeds() -> None:
    st.session_state.seeds = {}
    st.rerun()


def _clear_search() -> None:
    st.session_state.search_query = ""


def _set_discover_method(method_key: str) -> None:
    st.session_state.discover_method = method_key


def _set_browse_genre(genre: str) -> None:
    st.session_state.browse_genre = genre


def _on_toggle_cookie_consent(widget_key: str) -> None:
    request_set_consent(bool(st.session_state.get(widget_key)))


@st.dialog("Báo cáo đánh giá mô hình", width="large")
def _show_reports_dialog() -> None:
    reports = load_evaluation_reports(REPORTS_DIR)
    if not reports:
        st.info("Chưa có báo cáo trong thư mục reports/.")
        return
    if "benchmark.json" in reports:
        bench = reports["benchmark.json"]
        st.markdown("**Offline Benchmark (Anime)**")
        st.caption(
            f"{bench.get('evaluated_users', 0)} người dùng test · "
            f"ngưỡng điểm ≥ {bench.get('positive_threshold', 7)} · {bench.get('split', '')}"
        )
        if "results" in bench:
            st.dataframe(pd.DataFrame(bench["results"]).T, use_container_width=True)
    if "catalog_audit.json" in reports:
        audit = reports["catalog_audit.json"]
        with st.expander("Thống kê catalog (catalog_audit.json)", expanded=False):
            st.json({k: v for k, v in audit.items() if k != "examples"})


def _render_settings_popover(recommender: Recommender, cookie_manager: Any) -> None:
    with st.popover("Cài đặt", use_container_width=True):
        st.markdown("**Tùy chọn hiển thị**")
        st.session_state.sfw_only = st.checkbox(
            "Chỉ hiện tác phẩm an toàn (SFW)",
            value=bool(st.session_state.sfw_only),
            key="ui_sfw_only",
        )
        st.session_state.exclude_franchise = st.checkbox(
            "Ẩn bản trùng tên ở loại hình còn lại",
            value=bool(st.session_state.exclude_franchise),
            key="ui_exclude_franchise",
        )
        st.session_state.allow_external_covers = st.checkbox(
            "Tự động tra ảnh bìa còn thiếu qua AniList/Jikan",
            value=bool(st.session_state.allow_external_covers),
            key="ui_allow_external_covers",
        )
        st.session_state.top_k = st.slider(
            "Số gợi ý hiển thị",
            min_value=5,
            max_value=25,
            step=5,
            value=int(st.session_state.top_k),
            key="ui_top_k",
        )

        st.divider()
        st.markdown("**Lưu trữ sở thích (Cookie)**")
        consent_val = st.session_state.get("cookie_consent")
        consent_wkey = f"ui_cookie_consent_{int(st.session_state.get('_consent_widget_gen', 0))}"
        st.checkbox(
            "Cho phép lưu sở thích bằng cookie",
            value=(consent_val is True),
            key=consent_wkey,
            on_change=_on_toggle_cookie_consent,
            args=(consent_wkey,),
        )

        seeds = st.session_state.get("seeds", {})
        if consent_val is True:
            msg = f"{len(seeds)} tác phẩm đã lưu trên trình duyệt này" if seeds else "Đã bật lưu cookie (chưa chọn tác phẩm)"
            st.markdown(
                f'<span class="session-badge"><span class="dot"></span>{msg}</span>',
                unsafe_allow_html=True,
            )
        elif consent_val is False:
            st.caption("Đang ở chế độ tạm thời — sở thích sẽ không lưu sau khi đóng trang.")
        else:
            st.caption("Bật tùy chọn trên để tự động ghi nhớ sở thích khi mở lại trang.")
        if st.button("Xóa dữ liệu cookie", key="clear_cookie_btn", use_container_width=True):
            request_clear_profile()
            st.rerun()

        with st.expander("Cấu hình nâng cao & dữ liệu", expanded=False):
            st.session_state.data_dir = st.text_input(
                "Thư mục chứa anime.csv / manga.csv",
                value=str(st.session_state.data_dir),
                placeholder="Để trống để dùng cache mặc định",
                key="ui_data_dir",
            )
            st.session_state.model_path = st.text_input(
                "Đường dẫn model collaborative",
                value=str(st.session_state.model_path),
                key="ui_model_path",
            )
            anime_n = int((recommender.items["media"] == "anime").sum())
            manga_n = int((recommender.items["media"] == "manga").sum())
            cf_state = "Đã nạp" if recommender.cf is not None else "Chưa có"
            st.caption(f"Catalog: {anime_n:,} anime · {manga_n:,} manga · CF: {cf_state}")
            if st.button("Xem báo cáo đánh giá", key="open_reports_btn", use_container_width=True):
                _show_reports_dialog()


def _resolve_data_dir(user_dir: str) -> str:
    """Prefer explicit path or env/kaggle cache, falling back to repo-bundled data/."""
    if user_dir:
        return user_dir
    default_paths = find_catalog_files(None)
    if "anime" in default_paths and "manga" in default_paths:
        return ""
    bundled = HERE / "data"
    if (bundled / "anime.csv").is_file() or (bundled / "manga.csv").is_file():
        return str(bundled)
    return ""


def main() -> None:
    st.set_page_config(
        page_title="AnimaShelf — Khám phá Anime & Manga",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    inject_styles()
    _init_session_state()

    # Cookie persistence
    cookie_manager = get_cookie_manager()
    restore_session_from_cookie(cookie_manager)

    data_dir = _resolve_data_dir(st.session_state.data_dir)
    source_paths = find_catalog_files(data_dir or None)
    if not source_paths:
        st.error("Chưa tìm thấy dữ liệu anime.csv / manga.csv. Mở Cài đặt hoặc xem README để cấu hình.")
        st.stop()

    model_file = Path(st.session_state.model_path).expanduser()
    model_mtime = model_file.stat().st_mtime if model_file.is_file() else 0.0

    try:
        recommender = get_recommender(data_dir, str(model_file), model_mtime)
        extra_meta = get_extra_metadata(data_dir)
        image_service = get_image_service()
    except Exception as error:
        st.error(f"Không nạp được dữ liệu: {error}")
        st.stop()

    # Compact header bar: Brand | Search | Settings
    seeds: dict[str, float] = st.session_state.seeds
    h_left, h_mid, h_clear, h_right = st.columns([2.0, 4.1, 0.55, 1.35], gap="small", vertical_alignment="center")
    with h_left:
        st.markdown(
            '<div class="brand-wrap">'
            '<div class="brand-title">AnimaShelf</div>'
            '<div class="brand-sub">Khám phá anime &amp; manga</div>'
            "</div>",
            unsafe_allow_html=True,
        )
    with h_mid:
        query = st.text_input(
            "Tìm kiếm tác phẩm",
            key="search_query",
            placeholder="Tìm theo tên tiếng Anh, Nhật hoặc Romaji (vd: Berserk, Monster, Frieren)...",
            label_visibility="collapsed",
        )
    with h_clear:
        if query:
            st.button(
                "✕",
                key="clear_search_btn",
                help="Xóa tìm kiếm",
                on_click=_clear_search,
                use_container_width=True,
            )
    with h_right:
        _render_settings_popover(recommender, cookie_manager)

    # Auto-save seeds and display preferences to cookie on change
    auto_save_on_change(cookie_manager, seeds)

    # Cookie consent prompt for first-time visitors (or after clearing cookies)
    if st.session_state.get("cookie_consent") is None and st.session_state.get("_cookie_restored"):
        render_cookie_consent_banner(
            on_accept=lambda: (request_set_consent(True), st.rerun()),
            on_decline=lambda: (request_set_consent(False), st.rerun()),
        )

    sfw_only: bool = st.session_state.sfw_only
    exclude_franchise: bool = st.session_state.exclude_franchise
    top_k: int = int(st.session_state.top_k)
    allow_network: bool = st.session_state.allow_external_covers

    def open_detail(item_key: str, reason: str = "") -> None:
        idx = recommender.by_key.get(item_key)
        row_dict = recommender.items.iloc[idx].to_dict() if idx is not None else {"key": item_key}
        resolved = image_service.resolve_item(row_dict, allow_network=allow_network)
        show_work_detail_dialog(
            recommender=recommender,
            item_key=item_key,
            image=resolved,
            extra_meta=extra_meta,
            seeds=seeds,
            reason=reason,
            sfw_only=sfw_only,
        )

    # 1. Inline Search Results (Poster Grid)
    if query.strip():
        matches = search_items(recommender, query, media="both", sfw_only=sfw_only, limit=10)
        render_section_header(f'Kết quả cho "{query.strip()}"', f"{len(matches)} tác phẩm")
        if matches.empty:
            st.caption("Không tìm thấy tác phẩm phù hợp. Thử tên tiếng Nhật/Romaji hoặc tắt bộ lọc SFW trong Cài đặt.")
        else:
            search_images = _resolve_images_for_frames(image_service, [matches], allow_network=allow_network)
            render_card_grid(
                df=matches,
                images=search_images,
                extra_meta=extra_meta,
                seeds=seeds,
                key_prefix="search",
                columns_per_row=5,
                show_reason=False,
                on_open_detail=open_detail,
                on_toggle_seed=_toggle_seed,
            )

    # 2. Taste Shelf (scales for any number of items)
    if seeds:
        seed_rows = _rows_for_keys(recommender, list(seeds.keys()))
        seed_images = _resolve_images_for_frames(image_service, [], extra_rows=seed_rows, allow_network=allow_network)
        render_taste_shelf(
            recommender=recommender,
            seeds=seeds,
            images=seed_images,
            extra_meta=extra_meta,
            on_open_detail=open_detail,
            on_update_rating=_update_seed_rating,
            on_remove_seed=_remove_seed,
            on_clear_all=_clear_all_seeds,
        )

    # 3. Genre filter pills (replaces starter preset buttons)
    top_genres = ["Tất cả"] + get_top_genres(recommender, limit=14, sfw_only=sfw_only)
    active_genre: str = st.session_state.get("browse_genre", "Tất cả")
    selected_pill = render_genre_chips(top_genres, active_genre, key_prefix="gf")
    if selected_pill != active_genre:
        st.session_state.browse_genre = selected_pill
        st.rerun()

    # 4. Main Content-First Workspace Tabs
    tab_discover, tab_compare = st.tabs(["Khám phá & Đề xuất", "So sánh phương pháp"])

    with tab_discover:
        f1, f2 = st.columns([2.5, 1.0], gap="medium")
        available_methods = [
            spec.key
            for spec in METHOD_SPECS
            if (not spec.requires_cf or recommender.cf is not None)
        ]
        selected_method = f1.selectbox(
            "Cách gợi ý",
            options=available_methods,
            index=0,
            format_func=lambda k: METHOD_BY_KEY[k].label,
            key="discover_method",
        )
        selected_media = f2.selectbox(
            "Loại hình",
            options=list(MEDIA_OPTIONS.keys()),
            format_func=lambda k: MEDIA_OPTIONS[k],
            key="discover_media",
        )
        selected_genre = active_genre

        spec = METHOD_BY_KEY[selected_method]
        if seeds or not spec.requires_seeds:
            seed_items = list(seeds.items())
            try:
                results = recommend_items(
                    recommender=recommender,
                    seeds=seed_items,
                    method=selected_method,
                    media=selected_media,
                    genre=selected_genre,
                    k=top_k,
                    sfw_only=sfw_only,
                    exclude_franchise=exclude_franchise,
                )
            except Exception as exc:
                st.warning(f"Không thể tạo gợi ý bằng phương pháp này: {exc}")
                results = recommender.items.iloc[:0]

            render_section_header(
                spec.short_label if not seeds else f"Đề xuất theo {spec.short_label}",
                spec.description,
            )
            if results.empty:
                st.info(
                    explain_empty_recommendation(
                        recommender=recommender,
                        seeds=seed_items,
                        method=selected_method,
                        media=selected_media,
                    )
                )
                if selected_method in ("item_knn", "als"):
                    fb1, fb2, _ = st.columns([1.4, 1.4, 3.2], gap="small")
                    fb1.button(
                        "Dùng Hybrid",
                        key="fallback_hybrid_btn",
                        type="primary",
                        on_click=_set_discover_method,
                        args=("hybrid",),
                        use_container_width=True,
                    )
                    fb2.button(
                        "Dùng TF-IDF",
                        key="fallback_tfidf_btn",
                        on_click=_set_discover_method,
                        args=("tfidf",),
                        use_container_width=True,
                    )
            else:
                rec_images = _resolve_images_for_frames(image_service, [results], allow_network=allow_network)
                render_card_grid(
                    df=results,
                    images=rec_images,
                    extra_meta=extra_meta,
                    seeds=seeds,
                    key_prefix=f"rec_{selected_method}",
                    columns_per_row=5,
                    show_reason=True,
                    on_open_detail=open_detail,
                    on_toggle_seed=_toggle_seed,
                )
        else:
            # Cold-start curated galleries (Netflix/MAL style)
            shelves: list[tuple[str, str, pd.DataFrame]] = []
            if selected_media in ("both", "anime"):
                anime_top = explore_items(
                    recommender,
                    media="anime",
                    genre=selected_genre,
                    sfw_only=sfw_only,
                    limit=10,
                )
                shelves.append(("Anime nổi bật", "Xếp hạng theo điểm cộng đồng có điều chỉnh", anime_top))
            if selected_media in ("both", "manga"):
                manga_top = explore_items(
                    recommender,
                    media="manga",
                    genre=selected_genre,
                    sfw_only=sfw_only,
                    limit=10,
                )
                shelves.append(("Manga nổi bật", "Những bộ truyện được đánh giá cao nhất", manga_top))

            shelf_images = _resolve_images_for_frames(
                image_service, [df for _, _, df in shelves], allow_network=allow_network
            )
            for idx_shelf, (shelf_title, shelf_sub, shelf_df) in enumerate(shelves):
                render_section_header(shelf_title, shelf_sub)
                if shelf_df.empty:
                    st.caption("Không có tác phẩm phù hợp với bộ lọc thể loại.")
                else:
                    render_card_grid(
                        df=shelf_df,
                        images=shelf_images,
                        extra_meta=extra_meta,
                        seeds=seeds,
                        key_prefix=f"explore_{idx_shelf}",
                        columns_per_row=5,
                        show_reason=False,
                        on_open_detail=open_detail,
                        on_toggle_seed=_toggle_seed,
                    )

    with tab_compare:
        c1, c2 = st.columns([3.0, 1.0], gap="medium")
        default_compare = (
            ["hybrid", "item_knn", "tfidf", "lsa"]
            if recommender.cf is not None
            else ["hybrid", "tfidf", "lsa", "popularity"]
        )
        compare_selection = c1.multiselect(
            "Chọn các phương pháp để đối chiếu",
            options=[s.key for s in METHOD_SPECS],
            default=default_compare,
            format_func=lambda k: METHOD_BY_KEY[k].short_label,
            key="cmp_methods",
        )
        cmp_media = c2.selectbox(
            "Loại hình",
            options=list(MEDIA_OPTIONS.keys()),
            format_func=lambda k: MEDIA_OPTIONS[k],
            key="cmp_media",
        )

        if not seeds and any(METHOD_BY_KEY[m].requires_seeds for m in compare_selection):
            st.caption("Hãy chọn ít nhất 1 tác phẩm để so sánh các phương pháp cá nhân hóa.")

        if compare_selection:
            comparison = compare_methods(
                recommender=recommender,
                seeds=list(seeds.items()),
                methods=compare_selection,
                media=cmp_media,
                genre=active_genre,
                k=min(top_k, 12),
                sfw_only=sfw_only,
                exclude_franchise=exclude_franchise,
            )

            for method_key, err in comparison["errors"].items():
                label = METHOD_BY_KEY[method_key].short_label if method_key in METHOD_BY_KEY else method_key
                st.caption(f"{label}: {err}")

            summary_rows = comparison["summary"]
            if summary_rows:
                summary_df = pd.DataFrame(summary_rows)[["label", "count", "unique_picks", "avg_score", "diversity"]]
                summary_df.columns = ["Phương pháp", "Số gợi ý", "Gợi ý riêng biệt", "Điểm TB", "Độ đa dạng"]
                st.dataframe(summary_df, use_container_width=True, hide_index=True)

            all_cmp_frames = list(comparison["results"].values()) + [comparison["consensus"]]
            cmp_images = _resolve_images_for_frames(image_service, all_cmp_frames, allow_network=allow_network)

            consensus_df = comparison["consensus"]
            if not consensus_df.empty:
                render_section_header("Đồng thuận giữa nhiều phương pháp", f"{len(consensus_df)} tác phẩm cùng xuất hiện")
                render_card_grid(
                    df=consensus_df.head(5),
                    images=cmp_images,
                    extra_meta=extra_meta,
                    seeds=seeds,
                    key_prefix="cmp_consensus",
                    columns_per_row=5,
                    show_reason=True,
                    on_open_detail=open_detail,
                    on_toggle_seed=_toggle_seed,
                )

            valid_methods = [m for m in compare_selection if m in comparison["results"]]
            if valid_methods:
                method_tabs = st.tabs([METHOD_BY_KEY[m].short_label for m in valid_methods])
                for m_tab, method_key in zip(method_tabs, valid_methods):
                    with m_tab:
                        m_df = comparison["results"][method_key]
                        if m_df.empty:
                            st.caption("Không có kết quả.")
                        else:
                            render_card_grid(
                                df=m_df,
                                images=cmp_images,
                                extra_meta=extra_meta,
                                seeds=seeds,
                                key_prefix=f"cmp_{method_key}",
                                columns_per_row=5,
                                show_reason=True,
                                on_open_detail=open_detail,
                                on_toggle_seed=_toggle_seed,
                            )


if __name__ == "__main__":
    main()
