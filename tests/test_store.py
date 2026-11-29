import pytest

from croncat.store import Job, StoreError


def test_add_get_remove(store):
    store.add(Job(name="a", schedule="0 * * * *", command="true"))
    assert store.get("a").command == "true"
    with pytest.raises(StoreError):
        store.add(Job(name="a", schedule="0 * * * *", command="true"))
    store.remove("a")
    assert store.load() == []


def test_toggle_and_persist(store):
    store.add(Job(name="a", schedule="0 * * * *", command="true"))
    store.set_enabled("a", False)
    assert store.get("a").enabled is False
    assert Job.from_dict(store.load()[0].to_dict()).enabled is False


def test_broken_json(store):
    store.ensure()
    store.path.write_text("{", encoding="utf-8")
    with pytest.raises(StoreError):
        store.load()
