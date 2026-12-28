"""Long work in the background: in turn, only once, and safe if a worker stops."""

import pytest
from sqlalchemy import func, select, text, update

from app.setup.claims import get_draft
from app.setup.upload import add_file
from app.storage.database import action
from app.storage.tables import ClaimFile, Client, Failure, Job, JobKind, JobStatus
from app.web import needs, worker
from app.web.jobs import add_job
from app.web.worker import do_next_job
from tests.inward.review import INVOICES
from tests.samples import workbooks as samples
from tests.web.test_full_claim import TWO_B, fill, start


@pytest.fixture
def claim(browser):
    return start(browser)[1]


def ask_upload(browser, claim, name="2b.xlsx", content=TWO_B):
    sent = {"data": {"kind": "GSTR-2B"}, "files": {"file": (name, content)}}
    return browser.ask("POST", f"{claim}/files", 202, **sent)["id"]


def show(browser, claim, job):
    return browser.ask("GET", f"{claim}/jobs/{job}")


def names(browser, claim):
    return [file["name"] for file in browser.ask("GET", f"{claim}/files")["files"]]


def test_progress_is_seen_meanwhile(browser, claim, monkeypatch):
    seen = []

    def watched(session, store, client, claim_id, kind, name, content, tell):
        def tell_and_look(*step):
            tell(*step)
            shown = show(browser, claim, job)
            seen.append((shown["status"], shown["step"], shown["number"], shown["of"]))

        return add_file(session, store, client, claim_id, kind, name, content, tell_and_look)

    monkeypatch.setattr(worker, "add_file", watched)
    job = ask_upload(browser, claim)
    assert show(browser, claim, job)["status"] == "Waiting"
    browser.work()
    assert seen == [("Working", "Reading the file", 1, 2), ("Working", "Saving the rows", 2, 2)]
    assert show(browser, claim, job)["status"] == "Done"


def test_a_file_that_cant_be_read_is_shown_with_its_error(browser, claim):
    assert browser.upload(claim, "GSTR-2B", "2b.xlsx", b"nothing")["status"] == "Done"
    [file] = browser.ask("GET", f"{claim}/files")["files"]
    assert file["error"]["name"] == "Can't read the file"
    browser.upload(claim, "GSTR-2B", "right.xlsx", TWO_B, instead_of=file["id"])
    [file] = browser.ask("GET", f"{claim}/files")["files"]
    assert (file["name"], file["error"]) == ("right.xlsx", None)
    assert len(list(browser.store.folder.iterdir())) == 1  # no copy left behind
    screen = browser.ask("DELETE", f"{claim}/files/{file['id']}")
    assert (screen["files"], len(screen["missing"])) == ([], 1)
    assert list(browser.store.folder.iterdir()) == []


def test_a_file_too_big(browser, claim, monkeypatch):
    monkeypatch.setattr(needs, "LARGEST_MB", 0)
    sent = {"data": {"kind": "GSTR-2B"}, "files": {"file": ("a.xlsx", TWO_B)}}
    assert browser.errors("POST", f"{claim}/files", **sent)[0][0] == "File too big"
    assert list(browser.store.folder.iterdir()) == []


def test_filling_before_the_files_are_ready(browser, claim):
    job = browser.job(claim, "POST", "/fill")
    assert (job["status"], job["errors"][0]["name"]) == ("Failed", "Can't be done now")


def test_one_claims_jobs_go_in_order_and_anothers_neednt_wait(browser, claim, saved):
    client = claim.split("/claims")[0]
    months = {"first": "042025", "last": "042025"}
    other = browser.ask("POST", f"{client}/claims", 201, json=months)["id"]
    first, second = ask_upload(browser, claim, "a"), ask_upload(browser, claim, "b")
    third = ask_upload(browser, f"{client}/claims/{other}", "c")
    with saved.connect() as one, saved.connect() as two, saved.connect() as three:
        assert worker._take(one) == first
        assert worker._take(two) == third  # not the second, as the first isn't done
        assert worker._take(three) is None
        one.execute(update(Job).where(Job.id == first).values(status=JobStatus.DONE))
        one.commit()
        assert worker._take(three) == second
        for connection in (one, two, three):
            worker.let_go(connection)


def test_a_worker_that_stops_halfway(browser, claim, saved):
    job = ask_upload(browser, claim)
    with saved.connect() as stopped:
        assert worker._take(stopped) == job
        stopped.execute(update(Job).values(status=JobStatus.WORKING, tries=1))
        stopped.commit()
        assert not do_next_job(saved, browser.store)
        stopped.invalidate()  # its connection ends with it
    assert do_next_job(saved, browser.store)
    assert show(browser, claim, job)["status"] == "Done"
    assert names(browser, claim) == ["2b.xlsx"]


def test_a_job_that_stops_every_worker_is_given_up(browser, claim, saved):
    job = ask_upload(browser, claim)
    with action(saved) as session:
        session.execute(update(Job).values(status=JobStatus.WORKING, tries=worker.MOST_TRIES))
    browser.work()
    assert show(browser, claim, job)["errors"][0]["name"] == "Something went wrong"
    assert list(browser.store.folder.iterdir()) == []


def test_nothing_is_saved_if_it_breaks(browser, claim, saved, monkeypatch):
    def broken(*args):
        add_file(*args)
        raise KeyError("a mistake in the tool")

    monkeypatch.setattr(worker, "add_file", broken)
    job = ask_upload(browser, claim)
    browser.work()
    shown = show(browser, claim, job)
    assert (shown["status"], shown["errors"][0]["name"]) == ("Failed", "Something went wrong")
    with action(saved) as session:
        assert session.scalar(select(func.count()).select_from(ClaimFile)) == 0
        assert session.scalar(select(Failure.place)) == f"job {job}"
    assert list(browser.store.folder.iterdir()) == []


def test_uploading_never_waits_for_other_work_on_the_claim(browser, claim, saved):
    with action(saved) as busy, action(saved) as uploading:
        client = busy.scalar(select(Client))
        held = get_draft(busy, client, int(claim.split("/")[-1]))  # as a job holds it
        uploading.execute(text("SET LOCAL lock_timeout = '1s'"))
        add_job(uploading, client, held.id, JobKind.FILL)


def test_a_job_is_shown_only_for_its_own_claim(browser, claim):
    client = claim.split("/claims")[0]
    months = {"first": "042025", "last": "042025"}
    other = browser.ask("POST", f"{client}/claims", 201, json=months)["id"]
    job = ask_upload(browser, claim)
    browser.ask("GET", f"{client}/claims/{other}/jobs/{job}", 404)


def test_removing_a_claim_with_work_waiting(browser, claim):
    ask_upload(browser, claim)
    browser.ask("DELETE", claim, 204, params={"seen": 1})
    browser.work()
    assert list(browser.store.folder.iterdir()) == []


def test_new_files_keep_the_clients_changes(browser, claim):
    fill(browser, claim)
    two_b = browser.ask("GET", f"{claim}/files")["files"][0]
    new = samples.Invoice(samples.KESTREL, "KA/9", "09/03/2025", 100, igst=18)
    more = samples.to_bytes(samples.gstr_2b([*INVOICES, new]))
    browser.upload(claim, "GSTR-2B", "2b.xlsx", more, instead_of=two_b["id"])
    assert browser.ask("GET", f"{claim}/files")["claim"]["needs_filling"]
    assert browser.job(claim, "POST", "/fill")["status"] == "Done"
    found = browser.ask("GET", f"{claim}/inward/rows", params={"search": "KA/9"})
    assert found["found"] == 1
