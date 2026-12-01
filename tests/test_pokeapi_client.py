import pytest

from data.pokeapi_client import BASE_URL, PokeApiClient, TransientError


def recording_fetch(response=None):
    calls = []

    def fetch(url):
        calls.append(url)
        return response if response is not None else {"url": url}

    return fetch, calls


def test_get_fetches_once_then_serves_from_cache(tmp_path):
    fetch, calls = recording_fetch({"name": "garchomp"})
    client = PokeApiClient(tmp_path, fetch=fetch)

    assert client.get("pokemon/445") == {"name": "garchomp"}
    assert client.get("pokemon/445") == {"name": "garchomp"}
    assert calls == [f"{BASE_URL}pokemon/445/"]


def test_cache_persists_across_client_instances(tmp_path):
    fetch, _ = recording_fetch({"name": "garchomp"})
    PokeApiClient(tmp_path, fetch=fetch).get("pokemon/445")

    def offline(url):
        raise AssertionError(f"should not fetch {url}")

    assert PokeApiClient(tmp_path, fetch=offline).get("pokemon/445") == {"name": "garchomp"}


def test_full_url_and_path_share_one_cache_entry(tmp_path):
    fetch, calls = recording_fetch({"name": "garchomp"})
    client = PokeApiClient(tmp_path, fetch=fetch)

    client.get(f"{BASE_URL}pokemon/445/")
    client.get("pokemon/445")

    assert len(calls) == 1


def test_rejects_urls_outside_pokeapi(tmp_path):
    client = PokeApiClient(tmp_path, fetch=recording_fetch()[0])

    with pytest.raises(ValueError):
        client.get("https://example.com/api/v2/pokemon/1/")


def test_retries_transient_errors_with_backoff(tmp_path):
    attempts = []

    def flaky(url):
        attempts.append(url)
        if len(attempts) < 3:
            raise TransientError("503")
        return {"ok": True}

    sleeps = []
    client = PokeApiClient(tmp_path, fetch=flaky, sleep=sleeps.append)

    assert client.get("move/89") == {"ok": True}
    assert sleeps == [1.0, 2.0]


def test_gives_up_after_max_attempts(tmp_path):
    attempts = []

    def down(url):
        attempts.append(url)
        raise TransientError("503")

    client = PokeApiClient(tmp_path, fetch=down, sleep=lambda s: None, attempts=3)

    with pytest.raises(TransientError):
        client.get("move/89")
    assert len(attempts) == 3


def test_refresh_bypasses_the_cache(tmp_path):
    PokeApiClient(tmp_path, fetch=recording_fetch({"v": 1})[0]).get("type/16")

    fetch, calls = recording_fetch({"v": 2})
    client = PokeApiClient(tmp_path, fetch=fetch, refresh=True)

    assert client.get("type/16") == {"v": 2}
    assert len(calls) == 1
    assert PokeApiClient(tmp_path, fetch=fetch).get("type/16") == {"v": 2}


def test_list_urls_returns_every_resource_url(tmp_path):
    listing = {
        "count": 2,
        "results": [
            {"name": "bulbasaur", "url": f"{BASE_URL}pokemon/1/"},
            {"name": "ivysaur", "url": f"{BASE_URL}pokemon/2/"},
        ],
    }
    fetch, calls = recording_fetch(listing)
    client = PokeApiClient(tmp_path, fetch=fetch)

    assert client.list_urls("pokemon") == [f"{BASE_URL}pokemon/1/", f"{BASE_URL}pokemon/2/"]
    assert calls == [f"{BASE_URL}pokemon/?limit=100000"]


def test_fetch_all_keeps_input_order(tmp_path):
    fetch, _ = recording_fetch()
    client = PokeApiClient(tmp_path, fetch=fetch)
    urls = [f"{BASE_URL}move/{n}/" for n in range(20)]

    assert [r["url"] for r in client.fetch_all(urls, workers=4)] == urls


def test_counts_cache_hits_and_misses(tmp_path):
    client = PokeApiClient(tmp_path, fetch=recording_fetch()[0])

    client.get("nature/1")
    client.get("nature/1")
    client.get("nature/2")

    assert (client.hits, client.misses) == (1, 2)
