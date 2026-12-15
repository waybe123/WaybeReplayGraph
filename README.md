# WaybeReplayGraph

Resume typed workflows from SQLite after interruption.

**1.2.0** · Windows · Python 3.12 · local use only

![Running application](docs/images/screenshot.png)

## Visual wiring and iteration recovery

Drag from a right port to a later left port, then choose Apply canvas. Rewiring replaces a single input or adds a join input. Drag the card body to move a node. Applied coordinates travel with exported JSON and are excluded from execution hashes. Use the edit form to configure a condition or 1–64 iterations. The Conditional loop template demonstrates both.

A when object uses node and equals to guard execution. Skipped paths propagate through dependent nodes. Join consumes active paths. For trim, prompt, retrieve, branch, repeat and llm each iteration receives the last output. Optional until stops on a matching substring. Each step commits to SQLite. No automatic iteration of HTTP or write operations. Network deadlines remain bounded by the underlying client timeouts, with an additional elapsed-time check.

Run `python validate.py` to reproduce [the interruption test](validation.json). We interrupted iteration two, resumed without redoing iteration one and moved nodes without losing the cached execution. The inactive path was skipped. Elapsed time 101 ms on Windows.


## Inspect and restore typed workflows

Choose Typed document to pass a parsed object into field, count the words, and route the integer through threshold using minimum|yes|no. Read accepts a small local .txt, .md or .json filename after explicit approval. Use a new run ID to refresh a previously cached document. The API rejects file reads. Graph snapshots and outputs are plaintext in history.db. Keep sensitive content out of this directory.

Inspect inputs and outputs after running. Version history restores execution definitions for the same run ID. Layout remains in exported JSON. A changed definition reuses pure nodes only when the full node configuration and inputs match. Read, write, approvals, HTTP and inference are excluded from cross-version reuse. Text iterations remain bounded at 64, with per-iteration checkpoints. The timeout is checked after each operation, not a hard process deadline.

Run `python validate_revisions.py` for [the local revision test](revisions.json). Changing a threshold reused three of five nodes. The read needed fresh approval, the decision changed, and all five outputs were cached on the next replay. The check took 117 ms and included traversal rejection.


## Quick start

From the extracted source in PowerShell, with Python 3.12 on PATH, create a virtual environment. Review the prerequisites below first.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install .
python checks.py
python bench.py
.\launch.cmd
```

## Local workflow controls

Use Edit nodes and connections to append or rewire a node, then drag nodes to inspect the graph. JSON import uses the sidebar text field. Export saves the execution graph. Apply canvas before exporting positions. A changed graph creates a new execution version. Completed nodes replay their stored outputs. Writes require approval, exclusive file creation and a simple filename. Review the target after any interrupted write. Never approve untrusted instructions.

The branch argument uses substring|yes|no. The repeat operation repeats text 1–20 times. Set retries to 0–3 for transient failures on pure nodes. Timeout is in seconds, 1–90, with network timeouts and a deadline check on return. This is not process isolation. HTTP supports approved GET requests to exact trusted HTTPS URLs listed in REPLAYGRAPH_URLS, separated by spaces. Redirects and automatic HTTP retries are disabled. Interactive nodes cannot run through the REST API.

The Knowledge example ran on the LayerLab Qwen 0.5B Q4_K_M server and extracted 18761 from the supplied text. See knowledge.json. Replay checks include deliberate failure, cache reuse and exclusive file writes.


## Usage and architecture

Select Recovery, run twice and inspect cached nodes. Edit the ordered JSON graph in the sidebar. run(graph, run_id) keys checkpoints by graph content and run ID. Independent nodes in each level use three workers. Knowledge requires a local chat server on port 18761.

Set LOCAL_API_KEY to a random value of at least 24 characters and run python api.py. POST /run with Bearer authorization to 127.0.0.1 on port 18763 with JSON fields graph and run_id. Interactive nodes are disabled.

The Streamlit interface in app.py calls [replaygraph.py](replaygraph.py). The wheel installs the Python module. Keep the source folder for the interface and checks.

## Local evidence

| Workload | Observation |
|---|---|
| Injected failure | 2 nodes reused on resume, all 4 reused on replay |

Intel i7-12700H, 16 GB RAM, RTX 3060 Laptop 6 GB, Windows-11-10.0.26300-SP0, Python 3.12.16. See [benchmark.json](benchmark.json) for the recorded run. No direct upstream benchmark. [Design reference](https://docs.langchain.com/oss/python/langgraph/durable-execution).

No model required for deterministic checks.

## Limits and troubleshooting

Layout is draggable. Connections can be edited in the form or JSON. The database lock serializes runs. Plaintext history.db. File writes require approval and exclusive creation. Inspect interrupted writes before retrying.

Keep the UI on loopback. If launch fails, check the active interpreter and port availability. Use a separate writable working directory for each dataset. Do not supply credentials or untrusted local files.

## Roadmap

Distributed concurrency leases and incremental graph revisions.

See [contributing](CONTRIBUTING.md) and [security](SECURITY.md). MIT license for original code.


