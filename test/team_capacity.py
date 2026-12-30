"""Bounded, paced traffic in an isolated Hub. This does not measure peak capacity."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path
import tempfile
import time

from console_login import fixture
from team import API, BOOTSTRAP, provider, uid
from team_im import ROOMS


@contextmanager
def events(suite, space):
    conn = HTTPConnection("127.0.0.1", suite.port, timeout=4)
    try:
        conn.request(
            "GET",
            API + "/events",
            headers={
                "Cookie": suite.alice.cookie,
                "X-FunFleet-Space": space,
            },
        )
        with conn.getresponse() as response:
            assert response.status == 200
            read_refresh(response)
            yield response, conn.sock
    finally:
        conn.close()


def read_refresh(response):
    assert response.readline().startswith(b"id:")
    assert response.readline().strip() == b"data: refresh"
    assert response.readline() == b"\n"


def check(s):
    s.env["FUNFLEET_LOGIN"] = "casdoor"
    s.restart()
    alice = s.alice = s.login("owner", bootstrap=BOOTSTRAP)
    other = alice.call("POST", API + "/spaces", {"name": "quiet"})["id"]
    writers = [s.login("writer-" + str(i), s.invite()) for i in range(8)]
    group = alice.call(
        "POST",
        ROOMS,
        {
            "kind": "group",
            "name": "load",
            "members": [
                {"kind": "user", "id": c.call("GET", API + "/me")["id"]}
                for c in writers
            ],
        },
    )
    room = ROOMS + "/" + group["id"]
    path = room + "/messages"
    info = alice.call("GET", room)
    alice.call("GET", room, status=404, headers={"X-FunFleet-Space": other})
    with events(s, "default") as (active, _), events(s, other) as (quiet, sock):
        first = writers[0].call("POST", path, {"client_msg_id": uid(), "text": "first"})
        read_refresh(active)
        alice.call(
            "PUT",
            room + "/receipt",
            {"seq": first["seq"], "generation": info["generation"]},
        )
        read_refresh(active)
        # Both refreshes were consumed on the active stream. A global event
        # would also have reached the second subscription by now.
        sock.settimeout(0.5)
        try:
            unexpected = quiet.readline()
        except TimeoutError:
            pass
        else:
            raise AssertionError(
                ("unrelated space notified or closed", len(unexpected))
            )
    health = API + "/audit/health"
    before = alice.call("GET", health)

    def write(i):
        client = writers[i % len(writers)]
        body = {
            "client_msg_id": uid(),
            "text": f"bounded sample {i}",
            "room_version": info["version"],
        }
        start = time.monotonic()
        result = client.call("POST", path, body)
        elapsed = time.monotonic() - start
        if i % 13 == 0:
            assert client.call("POST", path, body) == result
        return result["seq"], elapsed

    start = time.monotonic()
    records = []
    with ThreadPoolExecutor(max_workers=len(writers)) as pool:
        for batch in range(64):
            time.sleep(max(0, start + batch * 0.5 - time.monotonic()))
            offset = batch * len(writers)
            records.extend(pool.map(write, range(offset, offset + len(writers))))
            assert alice.call("GET", room)["seq"] == first["seq"] + len(records)
    elapsed = time.monotonic() - start
    seq = sorted(r[0] for r in records)
    assert seq == list(range(first["seq"] + 1, first["seq"] + 1 + len(records)))
    after = alice.call("GET", health)
    locks = after["db_lock_count"] - before["db_lock_count"]
    waiting = after["db_lock_wait_us"] - before["db_lock_wait_us"]
    assert locks >= len(seq) and 0 <= waiting <= locks * after["max_db_lock_wait_us"]
    assert after["write_errors"] == before["write_errors"]
    times = sorted(round(ms * 1000, 2) for _, ms in records)
    print(
        f"6A08 scoped SSE, 8 writers, {len(seq)} ordered messages over {elapsed:.2f}s, "
        f"p50 {times[255]} ms, p95 {times[486]} ms, max {times[-1]} ms, "
        f"over 500 ms {sum(elapsed > 0.5 for _, elapsed in records)}, "
        f"mean lock wait {waiting/locks:.1f} us, peak {after['max_db_lock_wait_us']} us, "
        f"peak transaction {after['max_write_ms']} ms"
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp, provider() as issuer:
        suite = fixture(Path(temp), issuer)
        try:
            check(suite)
        finally:
            suite.stop()
