"""CPU-friendly catalog and recommendation methods for anime and manga."""

from __future__ import annotations

import ast
import os
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize


ROOT = Path(__file__).resolve().parent.parent
CACHE = Path.home() / ".cache/kagglehub/datasets/andreuvallhernndez/myanimelist/versions/8"
FIELDS = (
    "title", "type", "score", "scored_by", "status", "members", "sfw",
    "approved", "genres", "themes", "demographics", "synopsis",
    "main_picture", "url", "title_english", "title_japanese",
    "title_synonyms", "source", "episodes", "chapters", "volumes",
)


def parse_list(value: object) -> list[str]:
    if isinstance(value, list):
        return [str(x) for x in value if x]
    if not isinstance(value, str) or not value.strip():
        return []
    try:
        result = ast.literal_eval(value)
    except (ValueError, SyntaxError):
        return []
    return [str(x) for x in result] if isinstance(result, list) else []


def key_title(value: object) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    return re.sub(r"[^\w]+", " ", text).strip()


def find_catalog_files(data_dir: str | Path | None = None) -> dict[str, Path]:
    directory = Path(data_dir or os.getenv("MANGA_REC_DATA_DIR", CACHE)).expanduser()
    result = {}
    for media in ("anime", "manga"):
        path = directory / f"{media}.csv"
        if path.is_file():
            result[media] = path
    if "anime" not in result and data_dir is None and "MANGA_REC_DATA_DIR" not in os.environ:
        fallback = ROOT / "data_/anime_modifiedv1"
        if fallback.is_file():
            result["anime"] = fallback
    return result


def load_catalog(data_dir: str | Path | None = None) -> pd.DataFrame:
    paths = find_catalog_files(data_dir)
    if not paths:
        raise FileNotFoundError("Không tìm thấy anime.csv/manga.csv. Xem README để chọn MANGA_REC_DATA_DIR.")
    frames = []
    for media, path in paths.items():
        columns = pd.read_csv(path, nrows=0).columns
        id_col = f"{media}_id"
        use = [x for x in (*FIELDS, id_col) if x in columns]
        frame = pd.read_csv(path, usecols=use, low_memory=False)
        frame["media"] = media
        frame["item_id"] = pd.to_numeric(frame[id_col], errors="coerce")
        frames.append(frame.dropna(subset=["item_id"]))
    items = pd.concat(frames, ignore_index=True)
    for field in FIELDS:
        if field not in items:
            items[field] = np.nan
    items["item_id"] = items["item_id"].astype("int64")
    items["key"] = items["media"] + ":" + items["item_id"].astype(str)
    items = items.drop_duplicates("key").reset_index(drop=True)
    items["score"] = pd.to_numeric(items["score"], errors="coerce")
    items["scored_by"] = pd.to_numeric(items["scored_by"], errors="coerce").fillna(0).clip(lower=0)
    items["sfw"] = items["sfw"].fillna(False).astype(bool)
    for field in ("genres", "themes", "demographics", "title_synonyms"):
        items[field] = items[field].map(parse_list)
    for field in ("title", "synopsis", "title_english", "title_japanese", "source"):
        items[field] = items[field].fillna("").astype(str)
    items["title_key"] = items["title"].map(key_title)
    items["search_text"] = [
        " ".join(key_title(x) for x in (title, english, japanese, *synonyms))
        for title, english, japanese, synonyms in zip(
            items["title"], items["title_english"], items["title_japanese"], items["title_synonyms"]
        )
    ]
    # Bayesian mean within each media type; an unscored item gets the prior.
    popularity = np.zeros(len(items), dtype=np.float32)
    for media in items["media"].unique():
        mask = items["media"].eq(media).to_numpy()
        scores = items.loc[mask, "score"]
        votes = items.loc[mask, "scored_by"]
        prior = float(scores.mean()) if scores.notna().any() else 5.0
        m = max(50.0, float(votes.quantile(0.75)))
        popularity[mask] = ((votes * scores.fillna(prior) + m * prior) / (votes + m)).to_numpy()
    items["popularity"] = popularity / 10.0
    return items


class Recommender:
    def __init__(self, items: pd.DataFrame):
        self.items = items.reset_index(drop=True)
        self.by_key = {key: i for i, key in enumerate(self.items["key"])}
        self.tag_sets = [set(genres + themes) for genres, themes in zip(self.items["genres"], self.items["themes"])]
        self.tfidf = None
        self.tfidf_matrix = None
        self.lsa_matrix = None
        self.cf = None
        self.popularity_override = None
        self.relations = self._build_relations()

    def _build_relations(self) -> dict[int, list[int]]:
        groups: dict[str, dict[str, list[int]]] = {}
        for i, (title, media) in enumerate(zip(self.items["title_key"], self.items["media"])):
            if title:
                groups.setdefault(title, {}).setdefault(media, []).append(i)
        links: dict[int, list[int]] = {}
        for group in groups.values():
            for a in group.get("anime", []):
                for m in group.get("manga", []):
                    links.setdefault(a, []).append(m)
                    links.setdefault(m, []).append(a)
        return links

    def search(self, query: str, limit: int = 20) -> pd.DataFrame:
        term = key_title(query)
        if not term:
            return self.items.iloc[:0]
        mask = self.items["search_text"].str.contains(re.escape(term), regex=True)
        found = self.items.loc[mask].copy()
        if found.empty:
            return found
        found["exact"] = found["title_key"].eq(term)
        found["starts"] = found["title_key"].str.startswith(term)
        return found.sort_values(["exact", "starts", "popularity"], ascending=False).head(limit)

    def _documents(self) -> list[str]:
        docs = []
        for row in self.items.itertuples():
            tags = row.genres + row.themes + row.demographics
            docs.append((" ".join(tags) + " ") * 4 + row.synopsis[:1500])
        return docs

    def ensure_tfidf(self):
        if self.tfidf_matrix is None:
            self.tfidf = TfidfVectorizer(
                stop_words="english", max_features=30000, min_df=2,
                sublinear_tf=True, dtype=np.float32,
            )
            self.tfidf_matrix = self.tfidf.fit_transform(self._documents()).tocsr()

    def ensure_lsa(self):
        if self.lsa_matrix is None:
            self.ensure_tfidf()
            components = min(48, self.tfidf_matrix.shape[1] - 1, self.tfidf_matrix.shape[0] - 1)
            if components < 2:
                raise ValueError("Cần ít nhất 3 tác phẩm và 3 đặc trưng để xây LSA.")
            self.lsa_matrix = normalize(
                TruncatedSVD(n_components=components, n_iter=3, random_state=42)
                .fit_transform(self.tfidf_matrix).astype(np.float32)
            )

    def _indices(self, seeds: list[tuple[str, float]]) -> list[tuple[int, float]]:
        return [(self.by_key[key], float(weight)) for key, weight in seeds if key in self.by_key and weight]

    def content_scores(self, seeds: list[tuple[str, float]], method: str = "tfidf") -> np.ndarray:
        entries = self._indices(seeds)
        if method == "lsa":
            self.ensure_lsa()
            query = sum((self.lsa_matrix[i] * w for i, w in entries), np.zeros(self.lsa_matrix.shape[1], dtype=np.float32))
            norm = np.linalg.norm(query)
            return (self.lsa_matrix @ (query / norm)).astype(np.float32) if norm else np.zeros(len(self.items), dtype=np.float32)
        self.ensure_tfidf()
        if not entries:
            return np.zeros(len(self.items), dtype=np.float32)
        query = sparse.csr_matrix((1, self.tfidf_matrix.shape[1]), dtype=np.float32)
        for item_index, weight in entries:
            query = query + self.tfidf_matrix[item_index].multiply(np.float32(weight))
        query = normalize(query.tocsr())
        result = self.tfidf_matrix @ query.T
        return result.toarray().ravel().astype(np.float32)

    def relation_scores(self, seeds: list[tuple[str, float]]) -> np.ndarray:
        scores = np.zeros(len(self.items), dtype=np.float32)
        for i, weight in self._indices(seeds):
            if weight > 0:
                for target in self.relations.get(i, []):
                    scores[target] = max(scores[target], min(weight, 1.0))
        return scores

    def attach_cf(self, model) -> None:
        self.cf = model

    @staticmethod
    def _scale(values: np.ndarray) -> np.ndarray:
        values = np.nan_to_num(np.asarray(values, dtype=np.float32))
        positive = values[values > 0]
        if len(positive) == 0:
            return np.zeros_like(values)
        ceiling = max(float(np.percentile(positive, 99)), 1e-6)
        return np.clip(values / ceiling, 0, 1)

    def rank(
        self,
        seeds: list[tuple[str, float]],
        method: str = "hybrid",
        media: str = "both",
        k: int = 10,
        sfw_only: bool = True,
        exclude_franchise: bool = False,
        allowed_keys: set[str] | None = None,
    ) -> pd.DataFrame:
        allowed = {"popularity", "tfidf", "lsa", "relations", "item_knn", "als", "hybrid"}
        if method not in allowed:
            raise ValueError(f"Phương pháp không hỗ trợ: {method}")
        n = len(self.items)
        parts = {}
        if method in ("popularity", "hybrid"):
            parts["popularity"] = (
                self.popularity_override if self.popularity_override is not None
                else self.items["popularity"].to_numpy(dtype=np.float32)
            )
        if method in ("tfidf", "hybrid"):
            parts["tfidf"] = self.content_scores(seeds)
        if method == "lsa":
            parts["lsa"] = self.content_scores(seeds, "lsa")
        if method in ("relations", "hybrid"):
            parts["relations"] = self.relation_scores(seeds)
        if method in ("item_knn", "als", "hybrid") and self.cf is not None:
            cf_method = "als" if method == "als" else "item_knn"
            cf_scores = self.cf.scores(seeds, cf_method, self.by_key, n)
            if np.any(cf_scores > 0):
                parts[cf_method] = cf_scores
        if method in ("item_knn", "als") and self.cf is None:
            raise ValueError("Chưa có model collaborative. Chạy lệnh train với CSV tương tác.")
        if method in ("item_knn", "als") and method not in parts:
            return self.items.iloc[:0].copy()
        if method == "hybrid":
            weights = {"tfidf": 0.50, "relations": 0.15, "item_knn": 0.25, "popularity": 0.10}
            denominator = sum(weights[name] for name in parts)
            scores = sum((self._scale(values) * weights[name] / denominator for name, values in parts.items()), np.zeros(n, dtype=np.float32))
        else:
            scores = next(iter(parts.values())).copy()
        eligible = np.ones(n, dtype=bool)
        if allowed_keys is not None:
            eligible &= self.items["key"].isin(allowed_keys).to_numpy()
        if media != "both":
            eligible &= self.items["media"].eq(media).to_numpy()
        if sfw_only:
            eligible &= self.items["sfw"].to_numpy()
        seed_indices = [i for i, _ in self._indices(seeds)]
        eligible[seed_indices] = False
        if exclude_franchise:
            seed_titles = set(self.items.iloc[seed_indices]["title_key"])
            eligible &= ~self.items["title_key"].isin(seed_titles).to_numpy()
        scores[~eligible] = -np.inf
        if method == "relations":
            scores[scores <= 0] = -np.inf
        if method == "item_knn":
            scores[scores <= 0] = -np.inf
        if method == "als":
            scores[scores == 0] = -np.inf
        candidates = np.flatnonzero(np.isfinite(scores))
        top = candidates[np.argsort(scores[candidates])[-k:][::-1]] if len(candidates) else np.array([], dtype=int)
        output = self.items.iloc[top].copy()
        output["rank_score"] = scores[top]
        shared_tags = set().union(*(self.tag_sets[i] for i in seed_indices)) if seed_indices else set()
        related = {target for seed in seed_indices for target in self.relations.get(seed, [])}
        output["reason"] = [self.reason(i, shared_tags, related, method) for i in top]
        return output

    def reason(self, item_idx: int, shared_tags: set[str], related: set[int], method: str) -> str:
        if item_idx in related:
            return "Trùng tên với tác phẩm đã chọn ở loại hình còn lại; cần kiểm tra quan hệ chuyển thể."
        common = sorted(self.tag_sets[item_idx] & shared_tags)[:3]
        if method in ("item_knn", "als"):
            return "Dựa trên mẫu đánh giá của cộng đồng anime."
        if common:
            return "Chung chủ đề: " + ", ".join(common)
        return "Điểm cộng đồng có điều chỉnh theo số lượt đánh giá." if method == "popularity" else "Tương đồng nội dung mô tả."
