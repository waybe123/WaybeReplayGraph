import streamlit as st
from replaygraph import *
from streamlit_agraph import agraph, Node, Edge, Config

st.title("ReplayGraph")
st.caption("Durable local workflows   /   Inspect • resume • replay")
name = st.sidebar.selectbox("Template", list(examples))
rid = st.sidebar.text_input("Run ID", "local")
if "draft" in st.session_state:
    st.session_state[name] = st.session_state.pop("draft")
raw = st.sidebar.text_area(
    "Graph JSON", json.dumps(examples[name], indent=2), height=320, key=name
)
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
    inputs = st.multiselect(
        "Inputs",
        [n["id"] for n in graph[:idx] if TYPES[n["op"]] == str],
        default=current.get("in", []),
        key=name + target + "inputs",
    )
    arg = st.text_area("Argument", current.get("arg", ""), key=name + target + "arg")
    if st.button("Save node"):
        graph[idx : idx + 1] = [dict(current, op=op, arg=arg, **{"in": inputs})]
        validate(graph)
        st.session_state.draft = json.dumps(graph, indent=2)
        st.rerun()
    if idx == len(graph) - 1 and idx > 0 and st.button("Remove final node"):
        st.session_state.draft = json.dumps(graph[:-1], indent=2)
        st.rerun()
nodes = [
    Node(
        id=n["id"],
        label=n["id"] + " · " + n["op"],
        size=20,
        color="#ff9842",
        font={"color": "#ffffff"},
    )
    for n in graph
]
edges = [Edge(source=i, target=n["id"]) for n in graph for i in n.get("in", [])]
agraph(
    nodes,
    edges,
    Config(
        width=670,
        height=280,
        directed=True,
        physics=False,
        hierarchical=True,
        direction="LR",
    ),
)
approvals = [
    n["id"]
    for n in graph
    if n["op"] in ("approve", "write", "http")
    and st.checkbox(
        "Approve " + str(n),
        key=hashlib.sha256((raw + rid + n["id"]).encode()).hexdigest(),
    )
]
if st.button("Run or resume", type="primary"):
    try:
        r = run(graph, rid, approvals)
        st.table(r["events"])
        st.json(r["outputs"])
    except Exception as e:
        st.error(str(e) + " • completed checkpoints retained")
st.caption("Recovery template fails once. Run again with the same ID to resume.")

if Path("history.db").exists():
    with closing(sqlite3.connect("history.db")) as db:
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
