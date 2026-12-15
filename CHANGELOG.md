# 1.0.0

## Local workflow controls

Use Edit nodes and connections to append or rewire a node, then drag nodes to inspect the graph. JSON import uses the sidebar text field. Export saves the execution graph. Layout coordinates are transient. A changed graph creates a new execution version. Completed nodes replay their stored outputs. Writes require approval, exclusive file creation and a simple filename. Review the target after any interrupted write. Never approve untrusted instructions.

The branch argument uses substring|yes|no. The repeat operation repeats text 1–20 times. Set retries to 0–3 for transient failures on pure nodes. Timeout is in seconds, 1–90, with network timeouts and a deadline check on return. This is not process isolation. HTTP supports approved GET requests to exact trusted HTTPS URLs listed in REPLAYGRAPH_URLS, separated by spaces. Redirects and automatic HTTP retries are disabled. Interactive nodes cannot run through the REST API.

The Knowledge example ran on the LayerLab Qwen 0.5B Q4_K_M server and extracted 18761 from the supplied text. See knowledge.json. Replay checks include deliberate failure, cache reuse and exclusive file writes.
