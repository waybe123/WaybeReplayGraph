from replaygraph import *
import tempfile

with tempfile.TemporaryDirectory() as d:
    db = str(Path(d) / "run.db")
    for name in ["Document", "Structure", "Analysis"]:
        a = run(examples[name], db=db)
        assert run(examples[name], db=db)["outputs"] == a["outputs"]
    try:
        run(examples["Recovery"], db=db)
    except RuntimeError:
        pass
    else:
        raise AssertionError()
    assert [e["status"] for e in run(examples["Recovery"], db=db)["events"]] == [
        "cached"
    ] * 2 + ["executed"] * 2
    try:
        run(chain(("text", "x"), ("write", "denied.txt")), db=db)
    except PermissionError:
        pass
    else:
        raise AssertionError()
    try:
        validate(chain(("text", "a"), ("count",), ("trim",)))
    except ValueError:
        pass
    else:
        raise AssertionError()
print("Checks passed")
from contextlib import chdir

with tempfile.TemporaryDirectory() as d, chdir(d):
    assert run(examples["Routing"])["outputs"]["n2"] == "sendsend"
    g = chain(("text", "data"), ("write", "result.txt"))
    run(g, approve=["n1"])
    assert run(g)["events"][-1]["status"] == "cached"
    assert Path("result.txt").read_text() == "data"
    g = chain(("text", "data"), ("fail_once",))
    g[1]["retries"] = 1
    assert run(g)["outputs"]["n1"] == "data"
    for node in [
        ("http", "http://127.0.0.1/"),
        ("write", "../escape.txt"),
        ("repeat", "10000"),
    ]:
        try:
            run(chain(("text", "a"), node), approve=["n1"])
        except (ValueError, PermissionError):
            pass
        else:
            raise AssertionError("Unsafe operation")
