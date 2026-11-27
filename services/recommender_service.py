"""Business-layer orchestration for discovery shelves, taste profiles, and method comparison."""

from __future__ import annotations

import ast
from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Any

import numpy as np
import pandas as pd

from core import Recommender, find_catalog_files


@dataclass(frozen=True)
class MethodSpec:
    key: str
    label: str
    short_label: str
    description: str
    requires_seeds: bool = True
    requires_cf: bool = False


METHOD_SPECS: tuple[MethodSpec, ...] = (
    MethodSpec(
        key="hybrid",
        label="Đề xuất tổng hợp (Hybrid)",
        short_label="Hybrid",
        description="Kết hợp tương đồng nội dung, đánh giá cộng đồng và liên kết anime–manga.",
        requires_seeds=True,
    ),
    MethodSpec(
        key="item_knn",
        label="Theo gu cộng đồng (item-kNN)",
        short_label="item-kNN",
        description="Gợi ý dựa trên các anime được cộng đồng có cùng sở thích đánh giá cao.",
        requires_seeds=True,
        requires_cf=True,
    ),
    MethodSpec(
        key="als",
        label="Khám phá tiềm ẩn (ALS)",
        short_label="Implicit ALS",
        description="Mô hình nhân tử ẩn từ ma trận tương tác người dùng–anime.",
        requires_seeds=True,
        requires_cf=True,
    ),
    MethodSpec(
        key="tfidf",
        label="Nội dung tương đồng (TF-IDF)",
        short_label="TF-IDF",
        description="So khớp tóm tắt, thể loại và chủ đề với các tác phẩm bạn thích.",
        requires_seeds=True,
    ),
    MethodSpec(
        key="lsa",
        label="Chủ đề ngữ nghĩa (LSA)",
        short_label="LSA",
        description="Tìm tác phẩm gần nhau trong không gian chủ đề ngữ nghĩa.",
        requires_seeds=True,
    ),
    MethodSpec(
        key="relations",
        label="Chuyển thể & cùng tên",
        short_label="Cùng tên",
        description="Tìm bản anime hoặc manga trùng tên với tác phẩm đã chọn.",
        requires_seeds=True,
    ),
    MethodSpec(
        key="popularity",
        label="Thịnh hành & điểm cao",
        short_label="Thịnh hành",
        description="Xếp hạng theo điểm cộng đồng có điều chỉnh theo số lượt đánh giá.",
        requires_seeds=False,
    ),
)

METHOD_BY_KEY: dict[str, MethodSpec] = {spec.key: spec for spec in METHOD_SPECS}

STARTER_PACKS: tuple[dict[str, Any], ...] = (
    {
        "id": "shonen_classics",
        "label": "Hành động",
        "queries": [
            ("Fullmetal Alchemist: Brotherhood", "anime"),
            ("Hunter x Hunter (2011)", "anime"),
            ("One Piece", "manga"),
        ],
    },
    {
        "id": "seinen_dark",
        "label": "Tâm lý · Seinen",
        "queries": [
            ("Berserk", "manga"),
            ("Monster", "anime"),
            ("Death Note", "anime"),
        ],
    },
    {
        "id": "drama_slice",
        "label": "Đời thường",
        "queries": [
            ("Violet Evergarden", "anime"),
            ("Koe no Katachi", "manga"),
            ("3-gatsu no Lion", "anime"),
        ],
    },
)


def _format_authors(raw: object) -> str:
    if not isinstance(raw, str) or not raw.strip():
        return ""
    try:
        parsed = ast.literal_eval(raw)
    except (ValueError, SyntaxError):
        return ""
    if not isinstance(parsed, list):
        return ""
    names = []
    for entry in parsed[:3]:
        if isinstance(entry, dict):
            full = f"{entry.get('first_name', '')} {entry.get('last_name', '')}".strip()
            if full:
                names.append(full)
        elif isinstance(entry, str) and entry.strip():
            names.append(entry.strip())
    return ", ".join(dict.fromkeys(names))


def _format_studios(raw: object) -> str:
    if not isinstance(raw, str) or not raw.strip():
        return ""
    try:
        parsed = ast.literal_eval(raw)
    except (ValueError, SyntaxError):
        return ""
    if not isinstance(parsed, list):
        return ""
    return ", ".join(str(x).strip() for x in parsed[:3] if str(x).strip())


def _extract_year_str(start_year: object, start_date: object) -> str:
    for val in (start_year, start_date):
        if val is None or (isinstance(val, float) and np.isnan(val)):
            continue
        match = re.search(r"\b(19\d{2}|20\d{2})\b", str(val))
        if match:
            return match.group(1)
    return ""


def load_extra_metadata(data_dir: str | Path | None = None) -> dict[str, dict[str, str]]:
    """Read lightweight display-only fields (year, studio/author) without altering catalog_index."""
    paths = find_catalog_files(data_dir)
    meta: dict[str, dict[str, str]] = {}
    for media, path in paths.items():
        try:
            cols = set(pd.read_csv(path, nrows=0).columns)
        except OSError:
            continue
        id_col = f"{media}_id"
        wanted = [c for c in (id_col, "start_year", "start_date", "studios", "authors") if c in cols]
        if id_col not in wanted:
            continue
        df = pd.read_csv(path, usecols=wanted, low_memory=False)
        df[id_col] = pd.to_numeric(df[id_col], errors="coerce")
        df = df.dropna(subset=[id_col])
        ids = df[id_col].astype("int64").tolist()
        years = (
            df["start_year"].tolist() if "start_year" in df else [None] * len(df)
        )
        dates = (
            df["start_date"].tolist() if "start_date" in df else [None] * len(df)
        )
        creators = (
            df["studios"].map(_format_studios).tolist()
            if media == "anime" and "studios" in df
            else df["authors"].map(_format_authors).tolist()
            if media == "manga" and "authors" in df
            else [""] * len(df)
        )
        for item_id, y, d, creator in zip(ids, years, dates, creators):
            year_str = _extract_year_str(y, d)
            if year_str or creator:
                meta[f"{media}:{item_id}"] = {"year": year_str, "creator": creator}
    return meta


def get_top_genres(recommender: Recommender, limit: int = 24, sfw_only: bool = True) -> list[str]:
    counts: Counter[str] = Counter()
    df = recommender.items
    if sfw_only:
        df = df.loc[df["sfw"]]
    for genres in df["genres"]:
        counts.update(genres)
    return [genre for genre, _ in counts.most_common(limit)]


def explore_items(
    recommender: Recommender,
    media: str = "both",
    genre: str | None = None,
    sfw_only: bool = True,
    exclude_keys: set[str] | None = None,
    limit: int = 12,
    sort_by: str = "popularity",
) -> pd.DataFrame:
    """Return curated top catalog items for cold-start browsing and filtering."""
    df = recommender.items
    mask = np.ones(len(df), dtype=bool)
    if media != "both":
        mask &= df["media"].eq(media).to_numpy()
    if sfw_only:
        mask &= df["sfw"].to_numpy()
    if exclude_keys:
        mask &= ~df["key"].isin(exclude_keys).to_numpy()
    if genre and genre != "Tất cả":
        mask &= df["genres"].map(lambda g: genre in g).to_numpy()

    subset = df.loc[mask]
    if subset.empty:
        return subset
    if sort_by == "score":
        subset = subset.sort_values(["score", "scored_by"], ascending=[False, False])
    elif sort_by == "members":
        subset = subset.sort_values(["scored_by", "popularity"], ascending=[False, False])
    else:
        subset = subset.sort_values("popularity", ascending=False)
    return subset.head(limit).copy()


def search_items(
    recommender: Recommender,
    query: str,
    media: str = "both",
    sfw_only: bool = True,
    genre: str | None = None,
    limit: int = 18,
) -> pd.DataFrame:
    """Search catalog and apply optional media/SFW/genre filters."""
    matches = recommender.search(query, limit=max(limit * 3, 40))
    if matches.empty:
        return matches
    mask = np.ones(len(matches), dtype=bool)
    if media != "both":
        mask &= matches["media"].eq(media).to_numpy()
    if sfw_only:
        mask &= matches["sfw"].to_numpy()
    if genre and genre != "Tất cả":
        mask &= matches["genres"].map(lambda g: genre in g).to_numpy()
    return matches.loc[mask].head(limit).copy()


def resolve_starter_pack(recommender: Recommender, pack_id: str) -> dict[str, float]:
    """Resolve curated starter titles to actual catalog keys present in the loaded snapshot."""
    pack = next((p for p in STARTER_PACKS if p["id"] == pack_id), None)
    if not pack:
        return {}
    seeds: dict[str, float] = {}
    for title, media in pack["queries"]:
        matches = search_items(recommender, title, media=media, sfw_only=True, limit=3)
        if not matches.empty:
            seeds[str(matches.iloc[0]["key"])] = 2.0
    if not seeds:
        fallback = explore_items(recommender, media="both", sfw_only=True, limit=3)
        for key in fallback["key"].tolist():
            seeds[str(key)] = 1.0
    return seeds


def get_related_items(recommender: Recommender, key: str, sfw_only: bool = True, limit: int = 6) -> pd.DataFrame:
    """Return cross-media same-title counterparts for a work."""
    idx = recommender.by_key.get(key)
    if idx is None:
        return recommender.items.iloc[:0]
    targets = recommender.relations.get(idx, [])
    if not targets:
        return recommender.items.iloc[:0]
    df = recommender.items.iloc[targets].copy()
    if sfw_only:
        df = df.loc[df["sfw"]]
    return df.sort_values("popularity", ascending=False).head(limit)


def recommend_items(
    recommender: Recommender,
    seeds: list[tuple[str, float]],
    method: str = "hybrid",
    media: str = "both",
    genre: str | None = None,
    k: int = 15,
    sfw_only: bool = True,
    exclude_franchise: bool = False,
) -> pd.DataFrame:
    """Run Recommender.rank with optional post-filtering by genre while keeping core logic untouched."""
    if not genre or genre == "Tất cả":
        return recommender.rank(
            seeds=seeds,
            method=method,
            media=media,
            k=k,
            sfw_only=sfw_only,
            exclude_franchise=exclude_franchise,
        )
    allowed_keys = set(
        recommender.items.loc[recommender.items["genres"].map(lambda g: genre in g), "key"].tolist()
    )
    return recommender.rank(
        seeds=seeds,
        method=method,
        media=media,
        k=k,
        sfw_only=sfw_only,
        exclude_franchise=exclude_franchise,
        allowed_keys=allowed_keys,
    )


def _list_diversity(df: pd.DataFrame) -> float:
    if len(df) < 2:
        return 0.0
    tags = [set(g + t) for g, t in zip(df["genres"], df["themes"])]
    distances = []
    for i in range(len(tags)):
        for j in range(i + 1, len(tags)):
            union = tags[i] | tags[j]
            if union:
                distances.append(1.0 - len(tags[i] & tags[j]) / len(union))
    return float(np.mean(distances)) if distances else 0.0


def explain_empty_recommendation(
    recommender: Recommender,
    seeds: list[tuple[str, float]],
    method: str,
    media: str = "both",
) -> str:
    """Explain clearly why a method returned no items, especially for CF coverage limits."""
    if method in ("item_knn", "als"):
        if recommender.cf is None:
            return "Chưa nạp mô hình collaborative."
        positive = [(k, w) for k, w in seeds if w > 0]
        if not positive:
            return "item-kNN và ALS chỉ sử dụng các tác phẩm bạn đánh dấu Thích hoặc Rất thích."
        positive_anime = [k for k, _ in positive if k.startswith("anime:")]
        if not positive_anime:
            return (
                "Dữ liệu cộng đồng (item-kNN / ALS) chỉ hỗ trợ Anime do bộ rating chỉ có lịch sử xem Anime. "
                "Với Manga như Oyasumi Punpun, hãy dùng Hybrid, TF-IDF hoặc LSA."
            )
        in_cf = any(
            int(k.split(":", 1)[1]) in recommender.cf.by_anime
            for k in positive_anime
        )
        if not in_cf:
            return (
                "Anime bạn chọn chưa có trong tập dữ liệu rating cộng đồng (dữ liệu tương tác dừng ở năm 2016). "
                "Hãy dùng Hybrid, TF-IDF hoặc chọn thêm một anime kinh điển."
            )
        if media == "manga":
            return (
                "Mô hình collaborative (item-kNN / ALS) chỉ dự đoán điểm cho Anime, không có dữ liệu cộng đồng cho Manga. "
                "Hãy chuyển Loại hình sang Anime/Tất cả hoặc dùng Hybrid / TF-IDF."
            )
    if method == "relations":
        return "Không tìm thấy bản anime hoặc manga trùng tên phù hợp với bộ lọc hiện tại."
    return "Không có kết quả khớp bộ lọc hiện tại. Thử đổi thể loại hoặc loại hình."


def compare_methods(
    recommender: Recommender,
    seeds: list[tuple[str, float]],
    methods: list[str],
    media: str = "both",
    genre: str | None = None,
    k: int = 10,
    sfw_only: bool = True,
    exclude_franchise: bool = False,
) -> dict[str, Any]:
    """Compare multiple recommendation methods on the exact same taste profile and filters."""
    results_by_method: dict[str, pd.DataFrame] = {}
    errors_by_method: dict[str, str] = {}
    appearances: Counter[str] = Counter()
    rank_positions: dict[str, list[int]] = {}

    for method in methods:
        spec = METHOD_BY_KEY.get(method)
        if spec and spec.requires_seeds and not seeds:
            errors_by_method[method] = "Cần ít nhất 1 tác phẩm trong hồ sơ sở thích."
            continue
        if spec and spec.requires_cf and recommender.cf is None:
            errors_by_method[method] = "Chưa nạp mô hình collaborative."
            continue
        try:
            df = recommend_items(
                recommender=recommender,
                seeds=seeds,
                method=method,
                media=media,
                genre=genre,
                k=k,
                sfw_only=sfw_only,
                exclude_franchise=exclude_franchise,
            )
            if df.empty and method in ("item_knn", "als"):
                errors_by_method[method] = explain_empty_recommendation(
                    recommender, seeds, method, media=media
                )
                continue
            results_by_method[method] = df
            for pos, key in enumerate(df["key"].tolist(), start=1):
                appearances[key] += 1
                rank_positions.setdefault(key, []).append(pos)
        except Exception as exc:
            errors_by_method[method] = str(exc)

    summary_rows = []
    for method, df in results_by_method.items():
        keys = set(df["key"].tolist())
        unique_count = sum(1 for key in keys if appearances[key] == 1)
        avg_score = float(df["score"].dropna().mean()) if not df.empty and df["score"].notna().any() else 0.0
        summary_rows.append({
            "method": method,
            "label": METHOD_BY_KEY[method].short_label if method in METHOD_BY_KEY else method,
            "count": len(df),
            "unique_picks": unique_count,
            "avg_score": round(avg_score, 2) if avg_score else None,
            "diversity": round(_list_diversity(df), 2),
        })

    consensus_keys = [
        key for key, count in sorted(
            appearances.items(),
            key=lambda kv: (-kv[1], float(np.mean(rank_positions[kv[0]]))),
        )
        if count >= 2
    ]
    consensus_rows = []
    for key in consensus_keys[:10]:
        idx = recommender.by_key.get(key)
        if idx is not None:
            row = recommender.items.iloc[idx].copy()
            row["reason"] = f"Xuất hiện ở {appearances[key]}/{len(results_by_method)} phương pháp"
            consensus_rows.append(row)
    consensus_df = pd.DataFrame(consensus_rows) if consensus_rows else recommender.items.iloc[:0]

    return {
        "results": results_by_method,
        "errors": errors_by_method,
        "summary": summary_rows,
        "consensus": consensus_df,
    }


def load_evaluation_reports(reports_dir: Path) -> dict[str, dict[str, Any]]:
    """Load optional audit/benchmark JSON reports for the collapsible Settings/Evaluation drawer."""
    reports: dict[str, dict[str, Any]] = {}
    for filename in ("benchmark.json", "catalog_audit.json"):
        path = reports_dir / filename
        if not path.is_file():
            continue
        try:
            reports[filename] = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
    return reports
