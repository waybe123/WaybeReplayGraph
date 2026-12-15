from replaygraph import *
import tempfile, psutil

with tempfile.TemporaryDirectory() as d:
    db = str(Path(d) / "test.db")
    t = time.perf_counter()
    try:
        run(examples["Recovery"], db=db)
    except RuntimeError as e:
        failure = str(e)
    result = run(examples["Recovery"], db=db)
    print(
        json.dumps(
            dict(
                failure=failure,
                resume=result,
                replay=run(examples["Recovery"], db=db),
                seconds=time.perf_counter() - t,
                rss=psutil.Process().memory_info().rss,
            ),
            indent=2,
        )
    )
