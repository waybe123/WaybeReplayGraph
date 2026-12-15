import streamlit as st
from replaygraph import *
from streamlit_agraph import agraph, Node, Edge, Config

st.title("ReplayGraph")
st.caption("Durable local workflows   /   Inspect • resume • replay")
name = st.sidebar.selectbox("Template", list(examples))
rid = st.sidebar.text_input("Run ID", "local")
raw = st.sidebar.text_area(
    "Graph JSON", json.dumps(examples[name], indent=2), height=320, key=name
)
graph = json.loads(raw)
validate(graph)
st.sidebar.download_button("Export graph", raw, "graph.json")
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
    if n["op"] in ("approve", "write") and st.checkbox("Approve " + str(n))
]
if st.button("Run or resume", type="primary"):
    try:
        r = run(graph, rid, approvals)
        st.table(r["events"])
        st.json(r["outputs"])
    except Exception as e:
        st.error(str(e) + " • completed checkpoints retained")
st.caption("Recovery template fails once. Run again with the same ID to resume.")
