# WaybeReplayGraph

Resume typed workflows from SQLite after interruption.

**Development snapshot** · Windows · Python 3.12 · local use only

![Running application](docs/images/screenshot.png)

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

Layout is draggable, connections are edited in JSON. No general loop or HTTP nodes. Single runner per run ID. Plaintext history.db. File writes require approval and exclusive creation. Inspect interrupted writes before retrying.

Keep the UI on loopback. If launch fails, check the active interpreter and port availability. Use a separate writable working directory for each dataset. Do not supply credentials or untrusted local files.

## Roadmap

Visual edge editing and concurrency leases.

See [contributing](CONTRIBUTING.md) and [security](SECURITY.md). MIT license for original code.
