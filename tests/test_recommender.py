from pathlib import Path
import sys

import pandas as pd


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cli import split_per_user  # noqa: E402
from collaborative import CollaborativeModel, load_positive_ratings  # noqa: E402
from core import Recommender, load_catalog  # noqa: E402


def tiny_catalog(tmp_path):
    anime = pd.DataFrame([
        {"anime_id": 1, "title": "Sky Quest", "score": 8.5, "scored_by": 100, "sfw": True, "genres": "['Adventure']", "themes": "['Travel']", "demographics": "[]", "synopsis": "Friends travel through the sky."},
        {"anime_id": 2, "title": "Sky Journey", "score": 8.2, "scored_by": 90, "sfw": True, "genres": "['Adventure']", "themes": "['Travel']", "demographics": "[]", "synopsis": "Friends journey across the sky."},
        {"anime_id": 3, "title": "Cooking Club", "score": 7.5, "scored_by": 80, "sfw": True, "genres": "['Comedy']", "themes": "['Food']", "demographics": "[]", "synopsis": "Friends cook a meal."},
        {"anime_id": 4, "title": "Dinner Time", "score": 7.4, "scored_by": 70, "sfw": True, "genres": "['Comedy']", "themes": "['Food']", "demographics": "[]", "synopsis": "Friends cook dinner."},
    ])
    manga = pd.DataFrame([
        {"manga_id": 10, "title": "Sky Quest", "score": 8.1, "scored_by": 60, "sfw": True, "genres": "['Adventure']", "themes": "['Travel']", "demographics": "[]", "synopsis": "Friends travel through the sky."},
        {"manga_id": 11, "title": "Food Stories", "score": 7.0, "scored_by": 30, "sfw": True, "genres": "['Comedy']", "themes": "['Food']", "demographics": "[]", "synopsis": "Friends cook dinner."},
    ])
    anime.to_csv(tmp_path / "anime.csv", index=False)
    manga.to_csv(tmp_path / "manga.csv", index=False)
    return load_catalog(tmp_path)


def test_content_relations_and_hybrid_use_real_catalog_keys(tmp_path):
    rec = Recommender(tiny_catalog(tmp_path))
    assert rec.search("sky quest").iloc[0]["key"] in {"anime:1", "manga:10"}
    relation = rec.rank([("anime:1", 1)], "relations", "manga", 5)
    assert relation["key"].tolist() == ["manga:10"]
    for method in ("tfidf", "lsa", "hybrid", "popularity"):
        top = rec.rank([("anime:1", 1)], method, "both", 3)
        assert len(top) == 3
        assert "anime:1" not in top["key"].tolist()


def test_collaborative_models_and_user_split(tmp_path):
    catalog = tiny_catalog(tmp_path)
    source = pd.DataFrame([
        ("a", 1, 9), ("a", 2, 8), ("a", 3, 9),
        ("b", 1, 8), ("b", 2, 9), ("b", 4, 8),
        ("c", 2, 9), ("c", 3, 9), ("c", 4, 9),
        ("d", 1, 0), ("d", 4, 5),
    ], columns=["username", "animeid", "myscore"])
    path = tmp_path / "ratings.csv"
    source.to_csv(path, index=False)
    ratings = load_positive_ratings(path, set(catalog.loc[catalog.media == "anime", "item_id"]))
    assert len(ratings) == 9
    train, test = split_per_user(ratings)
    assert not set(zip(train.user, train.item)) & set(zip(test.user, test.item))
    model = CollaborativeModel(ratings, factors=2, iterations=2)
    model.fit_als()
    rec = Recommender(catalog)
    rec.attach_cf(model)
    for method in ("item_knn", "als", "hybrid"):
        top = rec.rank([("anime:1", 1)], method, "anime", 2)
        assert len(top) == 2
        assert "anime:1" not in top["key"].tolist()
