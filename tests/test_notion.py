from conftest import make_notes

from digest.notion import page_id_from
from digest.publishers.notion import NotionPublisher, page_blocks
from digest.render import to_markdown
from digest.ste import violations

PAGE_ID = "0123456789abcdef0123456789abcdef"


def page(status):
    select = {"name": status} if status else None
    return {"id": "p1", "url": "notion/p1", "properties": {"Status": {"select": select}}}


class FakeDatabase:
    id = "db"

    def __init__(self, pages):
        self.pages, self.calls = pages, []
        self.client = self

    def query(self, _filter):
        return self.pages

    def queued(self):
        return []

    def results(self, method, path, body=None):
        return [{"id": "old-block"}]

    def request(self, method, path, **kwargs):
        self.calls.append((method, path))
        return {"id": "p1", "url": "notion/p1"}


def test_page_id_from_link():
    assert page_id_from(f"https://www.notion.so/My-Page-{PAGE_ID}?source=copy_link") == PAGE_ID


def test_finished_page_is_left_alone(digest):
    database = FakeDatabase([page("Read")])
    assert NotionPublisher(database).publish(digest) == "notion/p1"
    assert database.calls == []


def test_unfinished_page_is_rewritten_not_duplicated(digest):
    database = FakeDatabase([page(None)])
    publisher = NotionPublisher(database)
    assert publisher.find("x") is None
    publisher.publish(digest)
    assert ("DELETE", "blocks/old-block") in database.calls
    assert ("POST", "pages") not in database.calls


def test_new_page_is_created(digest):
    database = FakeDatabase([])
    NotionPublisher(database).publish(digest)
    assert database.calls[0] == ("POST", "pages")


def test_timestamps_link_into_the_video(digest):
    link = "https://www.youtube.com/watch?v=abcdefghijk&t=65s"
    assert link in str(page_blocks(digest))
    assert link in to_markdown(digest)


def test_ste_check_finds_long_sentences_and_contractions():
    notes = make_notes(lessons=["word " * 26 + "end.", "It doesn't work.", "Banning comments helps."])
    assert len(violations(notes)) == 3
    assert violations(make_notes()) == []
