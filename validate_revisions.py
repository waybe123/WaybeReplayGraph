from replaygraph import *
from tempfile import TemporaryDirectory
from contextlib import chdir
import platform

with TemporaryDirectory() as tmp, chdir(tmp):
    t = time.perf_counter()
    doc = Path("note.json")
    doc.write_text('{"note":"Ship this revision now"}')
    g = [dict(n) for n in examples["Typed document"]]
    g[0].update(op="read", arg="note.json")

    def denied():
        try:
            run(g)
        except PermissionError:
            return
        raise AssertionError("Read must require approval")

    denied()
    first = run(g, approve=["n0"])
    g[-1]["arg"] = "5|long|short"
    denied()
    revision = run(g, approve=["n0"])
    assert first["outputs"]["n4"] == "long" and revision["outputs"]["n4"] == "short"
    assert [e["status"] for e in revision["events"]] == [
        "executed",
        "reused",
        "reused",
        "reused",
        "executed",
    ]
    replay = run(g)
    assert all(e["status"] == "cached" for e in replay["events"])
    g[0]["arg"] = "../denied.json"
    try:
        run(g, approve=["n0"])
    except ValueError:
        pass
    else:
        raise AssertionError("Traversal accepted")
    result = dict(
        seconds=time.perf_counter() - t,
        os=platform.platform(),
        first=first,
        revision=revision,
        replay=replay,
    )
Path("revisions.json").write_text(json.dumps(result, indent=2))
print(result["seconds"])
