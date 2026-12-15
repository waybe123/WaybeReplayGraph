import json, sqlite3, hashlib, time, sys, requests, re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

TYPES = {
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
    seen = {}
    levels = {}
    for node in graph:
        key, op, deps = node["id"], node["op"], node.get("in", [])
        if not re.fullmatch("[a-zA-Z0-9_]+", key) or key in seen or op not in TYPES:
            raise ValueError("Invalid node")
        if (op == "text" and deps) or (
            op != "text" and len(deps) != 1 and not (op == "join" and deps)
        ):
            raise ValueError("Wrong input count")
        if any(seen.get(k) != str for k in deps):
            raise ValueError("Expected preceding text output")
        seen[key] = TYPES[op]
        levels[key] = 1 + max((levels[k] for k in deps), default=0)
    return levels


def execute(node, inputs, failed):
    arg = node.get("arg", "")
    s = inputs[0] if inputs else ""
    op = node["op"]
    match op:
        case "text":
            return arg
        case "trim":
            return " ".join(s.split())
        case "retrieve":
            return "\n".join(
                line for line in s.splitlines() if arg.casefold() in line.casefold()
            )
        case "prompt":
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
                timeout=45,
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]


def run(graph, run_id="default", approve=(), db="history.db"):
    levels = validate(graph)
    out = {}
    events = []
    version = hashlib.sha256(
        json.dumps([run_id, graph], sort_keys=True).encode()
    ).hexdigest()

    def step(n):
        k = n["id"]
        op = n["op"]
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
            if op in ("approve", "write") and k not in approve:
                raise PermissionError("Approve " + k)

            def save(status, value):
                c.execute(
                    "INSERT OR REPLACE INTO log VALUES(?,?,?,?,?)",
                    (version, k, status, json.dumps(value), time.time()),
                )

            save("started", None)
            c.commit()
            try:
                v = execute(
                    n, [out[i] for i in n.get("in", [])], row and row[0] == "failed"
                )
                if type(v) != TYPES[op]:
                    raise TypeError("Unexpected output")
            except Exception as ex:
                save("failed", str(ex))
                raise
            save("done", v)
            return k, "executed", v

    with ThreadPoolExecutor(3) as pool:
        for level in sorted(set(levels.values())):
            for k, status, v in pool.map(
                step, [n for n in graph if levels[n["id"]] == level]
            ):
                events.append(dict(node=k, status=status))
                out[k] = v
    return dict(version=version, events=events, outputs=out)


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
    "Recovery": chain(
        ("text", "  Checkpoint   retained "), ("trim",), ("fail_once",), ("count",)
    ),
    "Document": chain(("text", " A   short note "), ("trim",), ("count",)),
    "Knowledge": chain(
        ("text", "Port 18761\nColor cyan"),
        ("retrieve", "Port"),
        ("prompt", "Which port? {input}"),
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
