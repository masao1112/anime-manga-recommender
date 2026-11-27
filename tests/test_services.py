from pathlib import Path
import sys
from unittest.mock import MagicMock

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from collaborative import CollaborativeModel  # noqa: E402
from core import Recommender, load_catalog  # noqa: E402
from services.image_service import ImageService, build_placeholder_data_uri, is_valid_image_url  # noqa: E402
from services.recommender_service import (  # noqa: E402
    compare_methods,
    explain_empty_recommendation,
    explore_items,
    get_related_items,
    get_top_genres,
    load_extra_metadata,
    recommend_items,
    resolve_starter_pack,
    search_items,
)
from services.session_persistence import (  # noqa: E402
    _sanitize_seeds,
    parse_profile_payload,
    restore_session_from_cookie,
)


def _sample_catalog(tmp_path: Path) -> pd.DataFrame:
    anime = pd.DataFrame([
        {
            "anime_id": 1,
            "title": "Sky Quest",
            "score": 8.9,
            "scored_by": 500,
            "sfw": True,
            "type": "tv",
            "episodes": 24,
            "start_year": 2020,
            "studios": "['Studio A']",
            "genres": "['Adventure', 'Fantasy']",
            "themes": "['Travel']",
            "demographics": "['Shounen']",
            "synopsis": "Friends travel through the sky.",
            "main_picture": "https://cdn.myanimelist.net/images/anime/1/1l.jpg",
        },
        {
            "anime_id": 2,
            "title": "Sky Journey",
            "score": 8.2,
            "scored_by": 300,
            "sfw": True,
            "type": "movie",
            "episodes": 1,
            "start_year": 2021,
            "studios": "['Studio B']",
            "genres": "['Adventure', 'Drama']",
            "themes": "['Travel']",
            "demographics": "[]",
            "synopsis": "Friends journey across the sky.",
            "main_picture": "",
        },
        {
            "anime_id": 3,
            "title": "Cooking Club",
            "score": 7.5,
            "scored_by": 200,
            "sfw": True,
            "type": "tv",
            "episodes": 12,
            "start_year": 2019,
            "studios": "['Studio C']",
            "genres": "['Comedy']",
            "themes": "['Food']",
            "demographics": "[]",
            "synopsis": "Friends cook a meal.",
            "main_picture": "https://cdn.myanimelist.net/images/questionmark_23.gif",
        },
    ])
    manga = pd.DataFrame([
        {
            "manga_id": 10,
            "title": "Sky Quest",
            "score": 8.7,
            "scored_by": 400,
            "sfw": True,
            "type": "manga",
            "chapters": 120,
            "start_date": "2018-04-01",
            "authors": "[{'first_name': 'Hana', 'last_name': 'Sato'}]",
            "genres": "['Adventure', 'Fantasy']",
            "themes": "['Travel']",
            "demographics": "[]",
            "synopsis": "Original manga about sky travelers.",
            "main_picture": "https://cdn.myanimelist.net/images/manga/10/10l.jpg",
        },
        {
            "manga_id": 11,
            "title": "Dark Abyss",
            "score": 8.4,
            "scored_by": 250,
            "sfw": False,
            "type": "manga",
            "chapters": 45,
            "start_date": "2017-01-10",
            "authors": "[{'first_name': 'Ken', 'last_name': 'Taro'}]",
            "genres": "['Horror']",
            "themes": "['Psychological']",
            "demographics": "[]",
            "synopsis": "Dark survival story.",
            "main_picture": "",
        },
    ])
    anime.to_csv(tmp_path / "anime.csv", index=False)
    manga.to_csv(tmp_path / "manga.csv", index=False)
    return load_catalog(tmp_path)


def test_image_validation_and_dataset_priority(tmp_path):
    assert is_valid_image_url("https://cdn.myanimelist.net/images/anime/1208/94745l.jpg")
    assert not is_valid_image_url("https://cdn.myanimelist.net/images/questionmark_23.gif")
    assert not is_valid_image_url("")

    service = ImageService(cache_path=tmp_path / "img_cache.json")
    item = {"key": "anime:1", "media": "anime", "item_id": 1, "title": "Sky Quest", "main_picture": "https://cdn.myanimelist.net/images/anime/1/1l.jpg"}
    res = service.resolve_item(item, allow_network=False)
    assert res.source == "dataset"
    assert not res.is_placeholder
    assert res.url == "https://cdn.myanimelist.net/images/anime/1/1l.jpg"

    missing = {"key": "anime:99", "media": "anime", "item_id": 99, "title": "No Cover", "main_picture": ""}
    res_miss = service.resolve_item(missing, allow_network=False)
    assert res_miss.is_placeholder
    assert res_miss.url.startswith("data:image/svg+xml;base64,")
    assert "'" not in build_placeholder_data_uri("O'Brien's Quest", "manga")


def test_image_service_anilist_batch_and_disk_cache(tmp_path):
    mock_session = MagicMock()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.content = b'{"data":{"m0":{"idMal":2,"coverImage":{"extraLarge":"https://s4.anilist.co/cover2.jpg"}}}}'
    mock_resp.json.return_value = {
        "data": {
            "m0": {
                "idMal": 2,
                "coverImage": {"extraLarge": "https://s4.anilist.co/cover2.jpg"},
            }
        }
    }
    mock_session.post.return_value = mock_resp

    cache_file = tmp_path / "img_cache.json"
    service = ImageService(cache_path=cache_file, session=mock_session)
    items = [
        {"key": "anime:1", "media": "anime", "item_id": 1, "title": "Sky Quest", "main_picture": "https://cdn.myanimelist.net/images/anime/1/1l.jpg"},
        {"key": "anime:2", "media": "anime", "item_id": 2, "title": "Sky Journey", "main_picture": ""},
    ]
    resolved = service.resolve_batch(items, allow_network=True, max_network_lookups=5)
    assert resolved["anime:1"].source == "dataset"
    assert resolved["anime:2"].source == "anilist"
    assert resolved["anime:2"].url == "https://s4.anilist.co/cover2.jpg"
    assert mock_session.post.call_count == 1

    # Subsequent instance reads from persistent cache with zero network calls
    service2 = ImageService(cache_path=cache_file, session=MagicMock())
    cached = service2.resolve_item({"key": "anime:2", "media": "anime", "item_id": 2, "title": "Sky Journey", "main_picture": ""}, allow_network=False)
    assert cached.source == "cache"
    assert cached.url == "https://s4.anilist.co/cover2.jpg"


def test_recommender_service_discovery_and_comparison(tmp_path):
    catalog = _sample_catalog(tmp_path)
    rec = Recommender(catalog)
    extra = load_extra_metadata(tmp_path)
    assert extra["anime:1"] == {"year": "2020", "creator": "Studio A"}
    assert extra["manga:10"] == {"year": "2018", "creator": "Hana Sato"}

    assert "Adventure" in get_top_genres(rec)
    assert "Horror" not in get_top_genres(rec, sfw_only=True)
    assert "Horror" in get_top_genres(rec, sfw_only=False)
    top_sfw = explore_items(rec, media="both", sfw_only=True, limit=10)
    assert "manga:11" not in top_sfw["key"].tolist()

    searched = search_items(rec, "sky", media="anime", sfw_only=True)
    assert searched["media"].eq("anime").all()

    related = get_related_items(rec, "anime:1", sfw_only=True)
    assert related["key"].tolist() == ["manga:10"]

    pack = resolve_starter_pack(rec, "shonen_classics")
    assert len(pack) >= 1

    filtered = recommend_items(rec, [("anime:1", 1.0)], method="tfidf", media="both", genre="Comedy", k=5)
    assert filtered["key"].tolist() == ["anime:3"]

    cmp_out = compare_methods(
        rec,
        seeds=[("anime:1", 2.0)],
        methods=["hybrid", "tfidf", "lsa", "item_knn"],
        media="both",
        k=3,
        sfw_only=True,
    )
    assert "item_knn" in cmp_out["errors"]
    assert "hybrid" in cmp_out["results"]
    assert "tfidf" in cmp_out["results"]
    assert len(cmp_out["summary"]) == 3


def test_explain_empty_cf_for_manga_only_seed(tmp_path):
    catalog = _sample_catalog(tmp_path)
    ratings = pd.DataFrame([
        ("u1", 1, 9), ("u1", 2, 8),
        ("u2", 1, 8), ("u2", 3, 9),
    ], columns=["user", "item", "rating"])
    cf = CollaborativeModel(ratings, factors=2, iterations=2)
    rec = Recommender(catalog)
    rec.attach_cf(cf)

    manga_seed = [("manga:10", 1.0)]
    res = recommend_items(rec, manga_seed, method="item_knn", media="both", k=5)
    assert res.empty
    msg = explain_empty_recommendation(rec, manga_seed, "item_knn", media="both")
    assert "Manga" in msg and "Hybrid" in msg

    cmp_out = compare_methods(rec, seeds=manga_seed, methods=["hybrid", "item_knn"], media="both", k=5)
    assert "item_knn" in cmp_out["errors"]
    assert "hybrid" in cmp_out["results"] and not cmp_out["results"]["hybrid"].empty


def test_parse_profile_payload_handles_raw_and_url_encoded_json():
    raw_json = '{"seeds":{"anime:1":2.0},"prefs":{"sfw_only":true}}'
    encoded = "%7B%22seeds%22%3A%7B%22anime%3A1%22%3A2.0%7D%2C%22prefs%22%3A%7B%22sfw_only%22%3Atrue%7D%7D"
    assert parse_profile_payload(raw_json) == {"seeds": {"anime:1": 2.0}, "prefs": {"sfw_only": True}}
    assert parse_profile_payload(encoded) == {"seeds": {"anime:1": 2.0}, "prefs": {"sfw_only": True}}
    assert parse_profile_payload("") is None
    assert parse_profile_payload("not-json") is None
    assert _sanitize_seeds({"anime:1": 2.0, "manga:5": -2.0}) == {"anime:1": 1.0, "manga:5": -1.0}


def test_restore_session_waits_for_cloud_cookie_manager_mount(monkeypatch):
    import services.session_persistence as sp

    fake_state: dict = {"seeds": {}, "cookie_consent": None}
    monkeypatch.setattr(sp.st, "session_state", fake_state)
    monkeypatch.setattr(sp.st, "context", type("Ctx", (), {"cookies": {}, "url": "https://animashelf.streamlit.app/"})())

    class FakeCookieManager:
        def __init__(self, cookies):
            self.cookies = cookies

        def get(self, key):
            return self.cookies.get(key)

    # Render #1: st.context.cookies empty (proxy stripped) and CookieManager not mounted yet (default={})
    cm_render1 = FakeCookieManager({})
    assert not restore_session_from_cookie(cm_render1)
    assert fake_state.get("_cookie_restored") is not True

    # Render #2: CookieManager React mounted and returned saved cookie
    cm_render2 = FakeCookieManager({
        sp.COOKIE_KEY: '{"consent":true,"seeds":{"anime:1":1.0},"prefs":{"top_k":10}}',
    })
    assert restore_session_from_cookie(cm_render2)
    assert fake_state.get("_cookie_restored") is True
    assert fake_state["cookie_consent"] is True
    assert fake_state["seeds"] == {"anime:1": 1.0}
    assert fake_state["top_k"] == 10
    assert sp._cookie_security_attrs() == ("none", True)

    # Cleared payload {"consent": null, "seeds": {}} restores consent=None so banner reappears
    cleared_state: dict = {"seeds": {}, "cookie_consent": True}
    monkeypatch.setattr(sp.st, "session_state", cleared_state)
    cm_cleared = FakeCookieManager({sp.COOKIE_KEY: '{"consent":null,"seeds":{}}'})
    assert not restore_session_from_cookie(cm_cleared)
    assert cleared_state["cookie_consent"] is None
    assert cleared_state["seeds"] == {}
