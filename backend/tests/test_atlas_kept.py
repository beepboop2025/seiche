"""The money-market atlas is built once for everybody who asks, and kept for minutes."""

import asyncio
import gzip
import json
import threading
import time

import httpx
import pytest
from fastapi.responses import JSONResponse

from seiche import api

PATH = "/api/v2/money-markets"


class Builds:
    """Stands in for the real build: counts, takes a moment, can fail or miss a market."""

    def __init__(self):
        self.count, self.faults, self.error, self.gate = 0, [], None, None

    def __call__(self, response):
        self.count += 1
        number = self.count
        if self.gate is not None:
            assert self.gate.wait(10)
        else:
            time.sleep(0.05)
        if self.error is not None:
            raise self.error
        return {"schema": "seiche.global-money-markets.v1", "build": number, "read_faults": list(self.faults)}


@pytest.fixture
def builds(monkeypatch):
    stand_in = Builds()
    monkeypatch.setattr(api, "global_money_markets_v2", stand_in)
    return stand_in


def read(story):
    async def run():
        transport = httpx.ASGITransport(app=api.app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await story(client)
    return asyncio.run(run())


def older(seconds):
    api._atlas_kept["at"] -= seconds


async def finished():
    await asyncio.gather(api._atlas_build, return_exceptions=True)


def test_one_build_serves_everybody_who_asks_meanwhile(builds):
    async def story(client):
        return await asyncio.gather(*(client.get(PATH) for _ in range(8)))
    answers = read(story)
    assert builds.count == 1
    assert {answer.status_code for answer in answers} == {200}
    assert {answer.json()["build"] for answer in answers} == {1}


def test_the_finished_answer_is_sent_again_with_its_age(builds):
    async def story(client):
        await client.get(PATH)
        older(200)
        return await client.get(PATH)
    answer = read(story)
    assert builds.count == 1 and answer.json()["build"] == 1
    assert 200 <= int(answer.headers["age"]) <= 205
    assert answer.headers["cache-control"] == "public, max-age=60, stale-while-revalidate=240"


def test_after_five_minutes_the_kept_answer_is_sent_at_once_and_one_build_runs(builds):
    async def story(client):
        await client.get(PATH)
        older(400)
        builds.gate = threading.Event()
        meanwhile = await asyncio.gather(*(client.get(PATH) for _ in range(5)))
        builds.gate.set()
        await finished()
        return meanwhile, await client.get(PATH)
    meanwhile, afterwards = read(story)
    assert {answer.json()["build"] for answer in meanwhile} == {1}
    assert builds.count == 2 and afterwards.json()["build"] == 2
    assert int(afterwards.headers["age"]) < 5


def test_an_answer_older_than_the_board_may_be_is_never_sent(builds):
    async def story(client):
        await client.get(PATH)
        older(api._ATLAS_KEEP_S)
        return await client.get(PATH)
    assert api._ATLAS_KEEP_S == api.assemble.CACHE_MIN * 60
    assert read(story).json()["build"] == 2


def test_an_answer_with_a_read_fault_is_sent_but_not_kept(builds):
    async def story(client):
        await client.get(PATH)
        older(400)
        builds.faults = [{"market_id": "US-USD"}]
        await client.get(PATH)
        await finished()
        faulty = await client.get(PATH)
        builds.faults = []
        return faulty, await client.get(PATH)
    faulty, whole = read(story)
    # The older, complete answer does not hide the fault, and the fault does not stay.
    assert faulty.json() == {"schema": "seiche.global-money-markets.v1", "build": 3,
                             "read_faults": [{"market_id": "US-USD"}]}
    assert whole.json()["build"] == 4 and whole.json()["read_faults"] == []


def test_a_failed_build_is_logged_and_the_next_reader_asks_again(builds, caplog):
    async def story(client):
        builds.error = RuntimeError("no database")
        first = await client.get(PATH)
        builds.error = None
        second = await client.get(PATH)
        older(400)
        builds.error = RuntimeError("no database")
        third = await client.get(PATH)
        await finished()
        return first, second, third, await client.get(PATH)
    first, second, third, fourth = read(story)
    assert first.status_code == 500 and "no database" not in first.text
    assert second.json()["build"] == third.json()["build"] == fourth.json()["build"] == 2
    assert "canonical atlas build failed" in caplog.text


def test_a_reader_who_gives_up_does_not_end_the_build(builds):
    async def story(client):
        builds.gate = threading.Event()
        impatient = asyncio.create_task(client.get(PATH))
        patient = asyncio.create_task(client.get(PATH))
        while builds.count == 0:
            await asyncio.sleep(0.01)
        impatient.cancel()
        await asyncio.gather(impatient, return_exceptions=True)
        builds.gate.set()
        return impatient.cancelled(), await patient
    gave_up, answer = read(story)
    assert gave_up and builds.count == 1 and answer.json()["build"] == 1


def test_the_bytes_are_those_of_an_ordinary_answer_packed_or_not(builds):
    async def story(client):
        packed = await client.send(client.build_request("GET", PATH, headers={"accept-encoding": "gzip"}), stream=True)
        raw = b"".join([part async for part in packed.aiter_raw()])
        return packed.headers, raw, await client.get(PATH, headers={"accept-encoding": "identity"})
    headers, raw, plain = read(story)
    ordinary = JSONResponse({"schema": "seiche.global-money-markets.v1", "build": 1, "read_faults": []}).body
    assert plain.content == gzip.decompress(raw) == ordinary
    assert headers["content-encoding"] == "gzip" and "content-encoding" not in plain.headers
    assert headers["vary"] == plain.headers["vary"] == "Accept-Encoding"
    assert plain.headers["content-type"] == headers["content-type"] == "application/json"
    json.loads(plain.content)
