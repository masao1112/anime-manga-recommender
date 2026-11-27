"""Item-neighbour and implicit ALS models trained from anime user scores."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse


def load_positive_ratings(
    path: str | Path,
    valid_anime_ids: set[int],
    min_score: float = 7,
    user_sample: float = 1.0,
    max_rows: int | None = None,
) -> pd.DataFrame:
    """Read large MAL-style CSVs in chunks. Stable user sampling keeps user histories intact."""
    if not 0 < user_sample <= 1:
        raise ValueError("user_sample phải thuộc (0, 1].")
    columns = pd.read_csv(path, nrows=0).columns.tolist()
    normalized = {re.sub(r"[^a-z0-9]", "", col.lower()): col for col in columns}
    aliases = {
        "user": ("userid", "username", "user"),
        "item": ("animeid", "malid"),
        "score": ("myscore", "rating", "score"),
    }
    chosen = {}
    for role, options in aliases.items():
        chosen[role] = next((normalized[name] for name in options if name in normalized), None)
        if chosen[role] is None:
            raise ValueError(f"CSV thiếu cột {role}; cột hiện có: {columns}")
    chunks = []
    rows_seen = 0
    for chunk in pd.read_csv(path, usecols=list(chosen.values()), chunksize=250_000, low_memory=False):
        if max_rows is not None:
            chunk = chunk.iloc[: max(0, max_rows - rows_seen)]
        rows_seen += len(chunk)
        users = chunk[chosen["user"]].astype(str)
        if user_sample < 1:
            stable_hash = pd.util.hash_pandas_object(users, index=False).to_numpy(dtype=np.uint64)
            chunk = chunk.loc[stable_hash % 1_000_000 < int(user_sample * 1_000_000)]
        items = pd.to_numeric(chunk[chosen["item"]], errors="coerce")
        scores = pd.to_numeric(chunk[chosen["score"]], errors="coerce")
        selected = chunk.loc[(scores >= min_score) & items.isin(valid_anime_ids)].copy()
        if not selected.empty:
            selected = selected.rename(columns={chosen["user"]: "user", chosen["item"]: "item", chosen["score"]: "rating"})
            selected["user"] = selected["user"].astype(str)
            selected["item"] = pd.to_numeric(selected["item"]).astype("int64")
            chunks.append(selected[["user", "item", "rating"]])
        if max_rows is not None and rows_seen >= max_rows:
            break
    if not chunks:
        raise ValueError("Không có tương tác dương sau lọc. Kiểm tra ID anime, ngưỡng điểm và tỷ lệ lấy mẫu.")
    return pd.concat(chunks, ignore_index=True).drop_duplicates(["user", "item"], keep="last")


class CollaborativeModel:
    def __init__(self, ratings: pd.DataFrame, factors: int = 16, iterations: int = 3, alpha: float = 15.0):
        users = pd.Index(ratings["user"].unique())
        items = pd.Index(ratings["item"].unique())
        u = users.get_indexer(ratings["user"])
        i = items.get_indexer(ratings["item"])
        self.user_ids = users.to_numpy()
        self.anime_ids = items.to_numpy(dtype=np.int64)
        self.by_anime = {int(item): j for j, item in enumerate(self.anime_ids)}
        self.matrix = sparse.csr_matrix(
            (np.ones(len(ratings), dtype=np.float32), (u, i)),
            shape=(len(users), len(items)), dtype=np.float32,
        )
        self.matrix.data[:] = 1
        self.factors = min(factors, max(2, min(self.matrix.shape)))
        self.iterations = iterations
        self.alpha = alpha
        self.item_factors = None
        self.item_user = self.matrix.T.tocsr()
        self.item_norm = np.sqrt(np.asarray(self.item_user.multiply(self.item_user).sum(axis=1)).ravel())

    @staticmethod
    def _update(ratings: sparse.csr_matrix, fixed: np.ndarray, alpha: float, regularization: float) -> np.ndarray:
        dim = fixed.shape[1]
        gram = fixed.T @ fixed
        identity = np.eye(dim, dtype=np.float32)
        output = np.zeros((ratings.shape[0], dim), dtype=np.float32)
        for row in range(ratings.shape[0]):
            indices = ratings.indices[ratings.indptr[row]:ratings.indptr[row + 1]]
            if len(indices) == 0:
                continue
            vectors = fixed[indices]
            lhs = gram + alpha * (vectors.T @ vectors) + regularization * identity
            rhs = (1 + alpha) * vectors.sum(axis=0)
            output[row] = np.linalg.solve(lhs, rhs)
        return output

    def fit_als(self, regularization: float = 0.1, random_state: int = 42) -> None:
        rng = np.random.default_rng(random_state)
        users, items = self.matrix.shape
        item_factors = rng.normal(0, 0.01, (items, self.factors)).astype(np.float32)
        for _ in range(self.iterations):
            user_factors = self._update(self.matrix, item_factors, self.alpha, regularization)
            item_factors = self._update(self.item_user, user_factors, self.alpha, regularization)
        self.item_factors = item_factors

    def scores(self, seeds: list[tuple[str, float]], method: str, catalog_by_key: dict[str, int], catalog_size: int) -> np.ndarray:
        output = np.zeros(catalog_size, dtype=np.float32)
        selected = []
        for key, weight in seeds:
            if not key.startswith("anime:") or weight <= 0:
                continue
            item = self.by_anime.get(int(key.split(":", 1)[1]))
            if item is not None:
                selected.append((item, float(weight)))
        if not selected:
            return output
        if method == "als":
            if self.item_factors is None:
                raise ValueError("ALS chưa được huấn luyện.")
            factor_indices = [i for i, _ in selected]
            vectors = self.item_factors[factor_indices]
            weights = np.array([w for _, w in selected], dtype=np.float32)
            gram = self.item_factors.T @ self.item_factors
            lhs = gram + self.alpha * (vectors.T @ (vectors * weights[:, None])) + 0.1 * np.eye(self.factors)
            rhs = (1 + self.alpha) * (vectors * weights[:, None]).sum(axis=0)
            user = np.linalg.solve(lhs, rhs)
            values = self.item_factors @ user
        elif method == "item_knn":
            profile = sparse.csr_matrix((1, self.matrix.shape[0]), dtype=np.float32)
            for seed_idx, weight in selected:
                if self.item_norm[seed_idx] > 0:
                    profile += self.item_user[seed_idx].multiply(np.float32(weight / self.item_norm[seed_idx]))
            common = (self.item_user @ profile.T).toarray().ravel()
            values = np.divide(common, self.item_norm, out=np.zeros_like(common), where=self.item_norm > 0)
        else:
            raise ValueError(f"CF method không hỗ trợ: {method}")
        for anime_id, value in zip(self.anime_ids, values):
            catalog_idx = catalog_by_key.get(f"anime:{anime_id}")
            if catalog_idx is not None:
                output[catalog_idx] = value
        return output
