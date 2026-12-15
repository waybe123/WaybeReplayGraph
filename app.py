import streamlit as st
from replaygraph import *
from streamlit.components.v1 import declare_component

st.title("ReplayGraph")
st.caption("Durable local workflows   /   Inspect • resume • replay")
name = st.sidebar.selectbox("Template", list(examples))
rid = st.sidebar.text_input("Run ID", "local")
if "draft" in st.session_state:
    st.session_state[name] = st.session_state.pop("draft")
if name not in st.session_state:
    st.session_state[name] = json.dumps(examples[name], indent=2)
raw = st.sidebar.text_area("Graph JSON", height=320, key=name)
try:
    graph = json.loads(raw)
except ValueError:
    st.error("Invalid JSON")
    st.stop()
validate(graph)
st.sidebar.download_button("Export graph", raw, "graph.json")
with st.expander("Edit nodes and connections"):
    target = st.selectbox("Node", ["Add"] + [n["id"] for n in graph])
    idx = (
        len(graph)
        if target == "Add"
        else next(i for i, n in enumerate(graph) if n["id"] == target)
    )
    current = (
        graph[idx] if idx < len(graph) else {"id": "node" + str(idx), "op": "trim"}
    )
    op = st.selectbox(
        "Operation",
        list(TYPES),
        index=list(TYPES).index(current["op"]),
        key=name + target + "op",
    )
    compatible = (
        [n["id"] for n in graph[:idx] if TYPES[n["op"]] == INPUT.get(op, str)]
        if op not in ("read", "text")
        else []
    )
    inputs = st.multiselect(
        "Inputs",
        compatible,
        default=[i for i in current.get("in", []) if i in compatible],
        key=name + target + "inputs",
    )
    arg = st.text_area("Argument", current.get("arg", ""), key=name + target + "arg")
    iterations = st.number_input(
        "Iterations",
        1,
        64,
        int(current.get("iterations", 1)),
        key=name + target + "times",
    )
    cond = st.selectbox(
        "Run if output matches",
        ["Always"] + [n["id"] for n in graph[:idx] if TYPES[n["op"]] == str],
        index=(
            ["Always"] + [n["id"] for n in graph[:idx] if TYPES[n["op"]] == str]
        ).index(current.get("when", {}).get("node", "Always")),
        key=name + target + "cond",
    )
    match = st.text_input(
        "Match value",
        current.get("when", {}).get("equals", ""),
        key=name + target + "value",
    )
    if st.button("Save node"):
        current = dict(current, iterations=iterations)
        current.pop("when", None)
        if cond != "Always":
            current["when"] = dict(node=cond, equals=match)
        graph[idx : idx + 1] = [dict(current, op=op, arg=arg, **{"in": inputs})]
        validate(graph)
        st.session_state.draft = json.dumps(graph, indent=2)
        st.rerun()
    if idx == len(graph) - 1 and idx > 0 and st.button("Remove final node"):
        st.session_state.draft = json.dumps(graph[:-1], indent=2)
        st.rerun()
canvas = declare_component(
    "flow_canvas", path=str(Path(__file__).parent.resolve() / "editor")
)
edited = canvas(graph=graph, key="canvas" + hashlib.sha256(raw.encode()).hexdigest())
if edited and edited != graph:
    try:
        validate(edited)
    except ValueError as error:
        st.warning(str(error))
    else:
        st.session_state.draft = json.dumps(edited, indent=2)
        st.rerun()
approvals = [
    n["id"]
    for n in graph
    if n["op"] in ACTIONS
    and st.checkbox(
        "Approve " + str(n),
        key=hashlib.sha256((raw + rid + n["id"]).encode()).hexdigest(),
    )
]
if st.button("Run or resume", type="primary"):
    try:
        r = run(graph, rid, approvals)
        with st.expander("Inspect inputs and outputs", expanded=True):
            for node, event in zip(
                sorted(graph, key=lambda n: validate(graph)[n["id"]]), r["events"]
            ):
                st.write(node["id"], event["status"])
                st.json(
                    dict(
                        inputs=[r["outputs"][k] for k in node.get("in", [])],
                        output=r["outputs"][node["id"]],
                    ),
                    expanded=False,
                )
        st.table(r["events"])
        st.json(r["outputs"])
    except Exception as e:
        st.error(str(e) + " • completed checkpoints retained")
if name == "Recovery":
    st.caption("Recovery template fails once. Run again with the same ID to resume.")

if Path("history.db").exists():
    with closing(sqlite3.connect("history.db")) as db:
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='versions'").fetchone():
            saved = dict(
                db.execute(
                    "SELECT version,graph FROM versions WHERE run_id=? ORDER BY ts DESC LIMIT 30",
                    (rid,),
                )
            )
            if saved:
                previous = st.sidebar.selectbox(
                    "Version history", list(saved), format_func=lambda x: x[:12]
                )
                if st.sidebar.button("Restore graph"):
                    st.session_state.draft = saved[previous]
                    st.rerun()
        with st.expander("Recent checkpoints"):
            st.table(
                [
                    dict(version=v[:10], node=k, state=s, output=x[:180])
                    for v, k, s, x in db.execute(
                        "SELECT version,key,status,value FROM log ORDER BY ts DESC LIMIT 20"
                    )
                ]
            )
st.caption(f"RAM • {psutil.Process().memory_info().rss >> 20} MiB")
