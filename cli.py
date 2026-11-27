"""Prepare data, train collaborative models, and run honest offline evaluation."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from collaborative import CollaborativeModel, load_positive_ratings
from core import Recommender, find_catalog_files, load_catalog


HERE = Path(__file__).resolve().parent


def write_report(report: dict, destination: str | Path) -> None:
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"Đã lưu: {path}")


def audit(data_dir: str | None, output: str) -> None:
    started = time.perf_counter()
    paths = find_catalog_files(data_dir)
    catalog = load_catalog(data_dir)
    model = Recommender(catalog)
    rating_path = HERE / "data/rating.csv"
    report = {
        "kind": "catalog_diagnostic_not_relevance_benchmark",
        "sources": {media: str(path) for media, path in paths.items()},
        "items": {media: int(sum(catalog.media == media)) for media in catalog.media.unique()},
        "synopsis_present": {media: int(sum((catalog.media == media) & catalog.synopsis.ne(""))) for media in catalog.media.unique()},
        "cross_media_same_title_pairs": int(sum(len(v) for i, v in model.relations.items() if catalog.iloc[i].media == "anime")),
        "ratings_available": rating_path.is_file(),
        "ranking_metrics": None,
        "ranking_metrics_reason": "Audit chỉ kiểm tra catalog. Chạy benchmark với CSV rating để có Recall/NDCG.",
    }
    examples = []
    for query in ("Fullmetal Alchemist: Brotherhood", "Berserk"):
        matches = model.search(query, 1)
        if matches.empty:
            continue
        key = matches.iloc[0]["key"]
        start = time.perf_counter()
        top = model.rank([(key, 1.0)], method="hybrid", media="both", k=5)
        examples.append({
            "query": key,
            "seconds_including_index_build_if_first": round(time.perf_counter() - start, 3),
            "top5": top[["key", "title", "reason"]].to_dict("records"),
        })
    report["examples"] = examples
    lsa_started = time.perf_counter()
    model.ensure_lsa()
    report["lsa_build_seconds"] = round(time.perf_counter() - lsa_started, 3)
    signature = [(media, str(path), path.stat().st_mtime_ns) for media, path in sorted(paths.items())]
    cache_path = HERE / "models/catalog_index.joblib"
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({
        "signature": signature, "catalog": catalog,
        "tfidf": model.tfidf, "tfidf_matrix": model.tfidf_matrix,
        "lsa_matrix": model.lsa_matrix,
    }, cache_path, compress=3)
    report["index_cache"] = str(cache_path)
    report["total_seconds"] = round(time.perf_counter() - started, 3)
    write_report(report, output)


def load_data_for_cf(args, catalog: pd.DataFrame) -> pd.DataFrame:
    valid_ids = set(catalog.loc[catalog.media == "anime", "item_id"].astype(int))
    return load_positive_ratings(
        args.ratings, valid_ids, min_score=args.min_score,
        user_sample=args.user_sample, max_rows=args.max_rows,
    )


def train(args, catalog: pd.DataFrame) -> None:
    ratings = load_data_for_cf(args, catalog)
    model = CollaborativeModel(ratings, factors=args.factors, iterations=args.iterations)
    started = time.perf_counter()
    model.fit_als()
    destination = Path(args.model)
    destination.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, destination, compress=3)
    print(json.dumps({
        "model": str(destination), "users": model.matrix.shape[0],
        "anime": model.matrix.shape[1], "positive_interactions": int(model.matrix.nnz),
        "train_seconds": round(time.perf_counter() - started, 3),
    }, ensure_ascii=False, indent=2))


def split_per_user(ratings: pd.DataFrame, seed: int = 42) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    train_parts, test_parts = [], []
    for _, group in ratings.groupby("user", sort=False):
        if len(group) < 3:
            train_parts.append(group)
            continue
        held = rng.choice(group.index.to_numpy(), size=max(1, int(np.ceil(len(group) * 0.2))), replace=False)
        test_parts.append(group.loc[held])
        train_parts.append(group.drop(held))
    if not test_parts:
        raise ValueError("Cần người dùng có ít nhất 3 anime thích để tạo tập test.")
    return pd.concat(train_parts), pd.concat(test_parts)


def list_diversity(top: pd.DataFrame) -> float:
    tags = [set(row.genres + row.themes) for row in top.itertuples()]
    distances = []
    for i in range(len(tags)):
        for j in range(i + 1, len(tags)):
            union = tags[i] | tags[j]
            if union:
                distances.append(1 - len(tags[i] & tags[j]) / len(union))
    return float(np.mean(distances)) if distances else 0.0


def benchmark(args, catalog: pd.DataFrame) -> None:
    ratings = load_data_for_cf(args, catalog)
    train_df, test_df = split_per_user(ratings)
    cf = CollaborativeModel(train_df, factors=args.factors, iterations=args.iterations)
    cf.fit_als()
    recommender = Recommender(catalog)
    recommender.attach_cf(cf)
    train_counts = np.asarray(cf.matrix.sum(axis=0)).ravel()
    historical_popularity = np.zeros(len(catalog), dtype=np.float32)
    for anime_id, count in zip(cf.anime_ids, train_counts):
        idx = recommender.by_key.get(f"anime:{anime_id}")
        if idx is not None:
            historical_popularity[idx] = np.log1p(count)
    recommender.popularity_override = historical_popularity
    methods = ("popularity", "tfidf", "lsa", "item_knn", "als", "hybrid")
    train_groups = train_df.groupby("user")
    test_groups = test_df.groupby("user")
    users = sorted(set(train_groups.groups) & set(test_groups.groups))
    if len(users) > args.max_eval_users:
        users = np.random.default_rng(42).choice(users, args.max_eval_users, replace=False).tolist()
    eligible_keys = {f"anime:{item}" for item in ratings["item"].astype(int).unique()}
    all_anime = len(eligible_keys)
    results = {}
    for method in methods:
        started = time.perf_counter()
        recalls, ndcgs, hits, diversities, recommended = [], [], [], [], set()
        for user in users:
            history = train_groups.get_group(user)
            held = set(test_groups.get_group(user)["item"].astype(int))
            seeds = [(f"anime:{item}", 1.0) for item in history["item"]]
            top = recommender.rank(seeds, method=method, media="anime", k=10, sfw_only=False, allowed_keys=eligible_keys)
            ids = top["item_id"].astype(int).tolist()
            positions = [j for j, item in enumerate(ids, start=1) if item in held]
            recalls.append(len(positions) / len(held))
            hits.append(float(bool(positions)))
            dcg = sum(1 / np.log2(pos + 1) for pos in positions)
            ideal = sum(1 / np.log2(pos + 1) for pos in range(1, min(len(held), 10) + 1))
            ndcgs.append(dcg / ideal if ideal else 0.0)
            diversities.append(list_diversity(top))
            recommended.update(ids)
        results[method] = {
            "recall_at_10": round(float(np.mean(recalls)), 5),
            "ndcg_at_10": round(float(np.mean(ndcgs)), 5),
            "hit_rate_at_10": round(float(np.mean(hits)), 5),
            "catalog_coverage_at_10": round(len(recommended) / all_anime, 5),
            "mean_genre_theme_diversity_at_10": round(float(np.mean(diversities)), 5),
            "seconds_total_including_first_index_build": round(time.perf_counter() - started, 3),
        }
    report = {
        "kind": "anime_offline_benchmark",
        "source": str(args.ratings), "positive_threshold": args.min_score,
        "user_sample": args.user_sample, "max_rows": args.max_rows,
        "split": "per-user random 80/20 positive holdout, seed=42; users with <3 positives train-only",
        "evaluated_users": len(users), "train_interactions": len(train_df),
        "test_interactions": len(test_df), "candidate_policy": "anime IDs present in rating source, except user's train positives",
        "note": "Popularity uses train interaction counts, not future catalog scores. Metadata catalog is newer than 2016 ratings; content results may still contain metadata time leakage. Unobserved items are unknown, not verified negatives.",
        "results": results,
    }
    write_report(report, args.output)


def main() -> None:
    parser = argparse.ArgumentParser(description="Anime & manga recommendation project")
    sub = parser.add_subparsers(dest="command", required=True)
    aud = sub.add_parser("audit", help="Catalog statistics and recommendation smoke test")
    aud.add_argument("--data-dir", default=None)
    aud.add_argument("--output", default=str(HERE / "reports/catalog_audit.json"))
    for name in ("train", "benchmark"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--data-dir", default=None)
        cmd.add_argument("--ratings", required=True)
        cmd.add_argument("--min-score", type=float, default=7)
        cmd.add_argument("--user-sample", type=float, default=1.0)
        cmd.add_argument("--max-rows", type=int, default=None)
        cmd.add_argument("--factors", type=int, default=16)
        cmd.add_argument("--iterations", type=int, default=3)
        if name == "train":
            cmd.add_argument("--model", default=str(HERE / "models/collaborative.joblib"))
        else:
            cmd.add_argument("--max-eval-users", type=int, default=200)
            cmd.add_argument("--output", default=str(HERE / "reports/benchmark.json"))
    args = parser.parse_args()
    if args.command == "audit":
        audit(args.data_dir, args.output)
    else:
        catalog = load_catalog(args.data_dir)
        (train if args.command == "train" else benchmark)(args, catalog)


if __name__ == "__main__":
    main()
