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
