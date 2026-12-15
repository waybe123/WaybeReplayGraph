import json, sqlite3, hashlib, time, sys, requests, re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import os, psutil
from filelock import FileLock
from contextlib import closing
from urllib.parse import urlsplit

INPUT = {"field": dict, "threshold": int}
ACTIONS = {"read", "write", "approve", "http"}
PURE = {
    "text",
    "prompt",
    "trim",
    "count",
    "json",
    "field",
    "threshold",
    "join",
    "retrieve",
    "repeat",
    "branch",
}
TYPES = {
    "field": str,
    "threshold": str,
    "read": str,
    "http": str,
    "branch": str,
    "repeat": str,
    "text": str,
    "trim": str,
    "retrieve": str,
    "prompt": str,
    "llm": str,
    "json": dict,
    "count": int,
    "approve": str,
    "write": str,
    "join": str,
    "fail_once": str,
}


def validate(graph):
    if not 1 <= len(graph) <= 64:
        raise ValueError("Use 1-64 nodes")
    seen = {}
    levels = {}
    for node in graph:
        key, op, deps = node["id"], node["op"], node.get("in", [])
        if not re.fullmatch("[a-zA-Z0-9_]+", key) or key in seen or op not in TYPES:
            raise ValueError("Invalid node")
        if (
            not isinstance(node.get("arg", ""), str)
            or len(node.get("arg", "")) > 100000
        ):
            raise ValueError("Invalid argument")
        if (
            not 0 <= node.get("retries", 0) <= 3
            or not 1 <= node.get("timeout", 45) <= 90
        ):
            raise ValueError("Invalid execution policy")
        if op == "repeat" and not 1 <= int(node["arg"]) <= 20:
            raise ValueError("Repeat limit")
        if (op in ("text", "read") and deps) or (
            op not in ("text", "read")
            and len(deps) != 1
            and not (op == "join" and deps)
        ):
            raise ValueError("Wrong input count")
        if any(seen.get(k) != INPUT.get(op, str) for k in deps):
            raise ValueError("Incompatible or missing input")
        if "when" in node:
            cond = node["when"]
            if (
                not isinstance(cond, dict)
                or seen.get(cond.get("node")) != str
                or not isinstance(cond.get("equals"), str)
            ):
                raise ValueError("Bad condition")
            deps = deps + [cond["node"]]
        loops = node.get("iterations", 1)
        if (
            type(loops) != int
            or not 1 <= loops <= 64
            or (
                loops > 1
                and op not in ("trim", "prompt", "retrieve", "llm", "branch", "repeat")
            )
        ):
            raise ValueError("Invalid loop")
        seen[key] = TYPES[op]
        levels[key] = 1 + max((levels[k] for k in deps), default=0)
    return levels


def execute(node, inputs, failed):
    arg = node.get("arg", "")
    s = inputs[0] if inputs else ""
    op = node["op"]
    match op:
        case "read":
            if not re.fullmatch(r"[a-zA-Z0-9_-]+[.](txt|md|json)", arg):
                raise ValueError("Simple document name required")
            p = Path(arg)
            if (
                p.is_symlink()
                or p.is_junction()
                or not p.is_file()
                or p.stat().st_nlink != 1
                or p.stat().st_size > 500000
            ):
                raise ValueError("Unsafe document")
            return p.read_text("utf8")
        case "threshold":
            limit, yes, no = arg.split("|", 2)
            return yes if s >= int(limit) else no
        case "field":
            if not isinstance(s.get(arg), str):
                raise ValueError("Expected a string field")
            return s[arg]
        case "branch":
            test, yes, no = arg.split("|", 2)
            return yes if test in s else no
        case "repeat":
            if len(s) * int(arg) > 500000:
                raise ValueError("Loop output limit")
            return s * int(arg)
        case "http":
            if (
                not arg
                or arg not in os.environ.get("REPLAYGRAPH_URLS", "").split()
                or urlsplit(arg).scheme != "https"
            ):
                raise PermissionError("Approve exact HTTPS URL in REPLAYGRAPH_URLS")
            with requests.Session() as client:
                client.trust_env = False
                with client.get(
                    arg,
                    timeout=node.get("timeout", 15),
                    stream=True,
                    allow_redirects=False,
                ) as response:
                    if response.status_code != 200:
                        raise ValueError("Expected HTTP 200")
                    return response.raw.read(500000).decode("utf8")
        case "text":
            return arg
        case "trim":
            return " ".join(s.split())
        case "retrieve":
            return "\n".join(
                line for line in s.splitlines() if arg.casefold() in line.casefold()
            )
        case "prompt":
            if len(s) * arg.count("{input}") > 500000:
                raise ValueError("Expansion limit")
            return arg.replace("{input}", s)
        case "json":
            return json.loads(s)
        case "count":
            return len(s.split())
        case "join":
            return arg.join(inputs)
        case "approve":
            return s
        case "fail_once":
            if not failed:
                raise RuntimeError("Injected failure")
            return s
        case "write":
            if not re.fullmatch(r"[a-zA-Z0-9_-]+\.txt", arg):
                raise ValueError("Simple .txt name required")
            with open(arg, "x", encoding="utf8") as f:
                f.write(s)
            return s
        case "llm":
            r = requests.post(
                "http://127.0.0.1:18761/v1/chat/completions",
                json={
                    "model": "local",
                    "messages": [{"role": "user", "content": s}],
                    "temperature": 0,
                    "max_tokens": 150,
                },
                timeout=node.get("timeout", 45),
                allow_redirects=False,
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]


def run(graph, run_id="default", approve=(), db="history.db"):
    with FileLock(str(db) + ".lock", timeout=3):
        return _locked_run(graph, run_id, approve, db)


def _locked_run(graph, run_id, approve, db):
    levels = validate(graph)
    out = {}
    events = []
    graph = [{k: v for k, v in n.items() if k != "xy"} for n in graph]
    version = hashlib.sha256(
        json.dumps([run_id, graph], sort_keys=True).encode()
    ).hexdigest()

    with closing(sqlite3.connect(db)) as registry:
        registry.execute(
            "CREATE TABLE IF NOT EXISTS versions(version PRIMARY KEY,run_id,graph,ts)"
        )
        registry.execute(
            "CREATE TABLE IF NOT EXISTS pure_cache(hash PRIMARY KEY,value)"
        )
        registry.execute(
            "INSERT OR IGNORE INTO versions VALUES(?,?,?,?)",
            (version, run_id, json.dumps(graph), time.time()),
        )
        registry.commit()

    def step(n):
        k = n["id"]
        op = n["op"]
        cond = n.get("when")
        if cond and out.get(cond["node"]) != cond["equals"]:
            return k, "skipped", None
        inputs = [out[i] for i in n.get("in", [])]
        if None in inputs:
            if op != "join" or not any(x is not None for x in inputs):
                return k, "skipped", None
            inputs = [x for x in inputs if x is not None]
        with __import__("contextlib").closing(
            sqlite3.connect(db, isolation_level=None)
        ) as c:
            c.execute(
                "CREATE TABLE IF NOT EXISTS log(version,key,status,value,ts,PRIMARY KEY(version,key))"
            )
            c.execute("BEGIN IMMEDIATE")
            row = c.execute(
                "SELECT status,value FROM log WHERE version=? AND key=?", (version, k)
            ).fetchone()
            if row and row[0] == "done":
                return k, "cached", json.loads(row[1])
            if op in ACTIONS and k not in approve:
                raise PermissionError("Approve " + k)

            def save(status, value):
                c.execute(
                    "INSERT OR REPLACE INTO log VALUES(?,?,?,?,?)",
                    (version, k, status, json.dumps(value), time.time()),
                )

            cache_key = hashlib.sha256(
                json.dumps(["1.2", run_id, n, inputs], sort_keys=True).encode()
            ).hexdigest()
            if op in PURE:
                hit = c.execute(
                    "SELECT value FROM pure_cache WHERE hash=?", (cache_key,)
                ).fetchone()
                if hit:
                    value = json.loads(hit[0])
                    save("done", value)
                    c.commit()
                    return k, "reused", value
            save("started", None)
            c.commit()
            try:
                retries = 0 if op in ACTIONS else n.get("retries", 0)
                for attempt in range(retries + 1):
                    start = time.monotonic()
                    try:
                        current = inputs
                        for turn in range(n.get("iterations", 1)):
                            ck = f"{k}:{turn}"
                            prior = c.execute(
                                "SELECT value FROM log WHERE version=? AND key=? AND status='done'",
                                (version, ck),
                            ).fetchone()
                            if prior:
                                v = json.loads(prior[0])
                            else:
                                v = execute(
                                    n,
                                    current,
                                    (row and row[0] == "failed") or attempt > 0,
                                )
                                if time.monotonic() - start > n.get("timeout", 45):
                                    raise TimeoutError("Node deadline")
                                if len(json.dumps(v)) > 2000000:
                                    raise ValueError("Output limit")
                                if type(v) != TYPES[op]:
                                    raise TypeError("Output mismatch")
                                if n.get("iterations", 1) > 1:
                                    c.execute(
                                        "INSERT OR REPLACE INTO log VALUES(?,?,?,?,?)",
                                        (
                                            version,
                                            ck,
                                            "done",
                                            json.dumps(v),
                                            time.time(),
                                        ),
                                    )
                            current = [v]
                            if (
                                n.get("until")
                                and isinstance(v, str)
                                and n["until"] in v
                            ):
                                break
                        break
                    except (RuntimeError, TimeoutError, requests.Timeout):
                        if attempt == retries:
                            raise
                        time.sleep(0.1 * (attempt + 1))
                if type(v) != TYPES[op]:
                    raise TypeError("Unexpected output")
            except Exception as ex:
                save("failed", str(ex))
                raise
            if op in PURE:
                c.execute(
                    "INSERT OR REPLACE INTO pure_cache VALUES(?,?)",
                    (cache_key, json.dumps(v)),
                )
            save("done", v)
            return k, "executed", v

    with ThreadPoolExecutor(3) as pool:
        for level in sorted(set(levels.values())):
            for k, status, v in pool.map(
                step, [n for n in graph if levels[n["id"]] == level]
            ):
                events.append(dict(node=k, status=status))
                out[k] = v
    return dict(
        version=version,
        events=events,
        outputs=out,
        rss_MiB=psutil.Process().memory_info().rss >> 20,
    )


def chain(*ops):
    return [
        dict(
            id=f"n{i}",
            op=x[0],
            arg=x[1] if len(x) > 1 else "",
            **({"in": [f"n{i - 1}"]} if i else {}),
        )
        for i, x in enumerate(ops)
    ]


examples = {
    "Typed document": chain(
        ("text", '{"note":"Ship the revised report"}'),
        ("json",),
        ("field", "note"),
        ("count",),
        ("threshold", "3|long|short"),
    ),
    "Conditional loop": [
        {"id": "source", "op": "text", "arg": "ready"},
        {"id": "route", "op": "branch", "arg": "ready|yes|no", "in": ["source"]},
        {
            "id": "format",
            "op": "prompt",
            "arg": "[{input}]",
            "in": ["source"],
            "iterations": 3,
            "when": {"node": "route", "equals": "yes"},
        },
        {
            "id": "other",
            "op": "prompt",
            "arg": "hold",
            "in": ["source"],
            "when": {"node": "route", "equals": "no"},
        },
        {"id": "merge", "op": "join", "in": ["format", "other"]},
    ],
    "Routing": chain(("text", "paid"), ("branch", "paid|send|hold"), ("repeat", "2")),
    "Recovery": chain(
        ("text", "  Checkpoint   retained "), ("trim",), ("fail_once",), ("count",)
    ),
    "Document": chain(("text", " A   short note "), ("trim",), ("count",)),
    "Knowledge": chain(
        ("text", "Port 18761\nColor cyan"),
        ("retrieve", "Port"),
        (
            "prompt",
            "Extract just the port number from the following line. Reply with digits only. Line: {input}",
        ),
        ("llm",),
    ),
    "Structure": chain(("text", '{"price":42}'), ("json",)),
    "Analysis": chain(
        ("text", "ready\npending\nready again"),
        ("retrieve", "ready"),
        ("trim",),
        ("count",),
    ),
}
if __name__ == "__main__":
    print(json.dumps(run(examples[sys.argv[1]]), indent=2))
