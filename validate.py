from replaygraph import *
from tempfile import TemporaryDirectory
from unittest.mock import patch
import platform

with TemporaryDirectory() as tmp:
    db = str(Path(tmp) / "state.db")
    g = examples["Conditional loop"]
    calls = []

    def interrupted(node, inputs, failed):
        if node["id"] == "format":
            calls.append(inputs[0])
            if len(calls) == 2:
                raise RuntimeError("Injected iteration 2 stop")
        return execute(node, inputs, failed)

    t = time.perf_counter()
    with patch("replaygraph.execute", side_effect=interrupted):
        try:
            run(g, db=db)
        except RuntimeError as e:
            assert "Injected" in str(e)
        else:
            raise AssertionError("Missing stop")
        resumed = run(g, db=db)
    assert resumed["outputs"]["merge"] == "[[[ready]]]" and calls == [
        "ready",
        "[ready]",
        "[ready]",
        "[[ready]]",
    ]
    assert resumed["outputs"]["other"] is None
    moved = [dict(n, xy=[10, 20]) for n in g]
    replay = run(moved, db=db)
    assert replay["version"] == resumed["version"] and all(
        e["status"] in ("cached", "skipped") for e in replay["events"]
    )
    data = dict(
        os=platform.platform(),
        seconds=time.perf_counter() - t,
        inputs=calls,
        resumed=resumed,
        replay=replay,
    )
    print(data)
    Path("validation.json").write_text(json.dumps(data, indent=2))
