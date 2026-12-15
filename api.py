from replaygraph import run


def invoke(data):
    graph = data["graph"]
    if any(n["op"] in ("write", "read", "approve", "http") for n in graph):
        raise ValueError("Interactive approval required")
    return run(graph, data["run_id"])


import json, secrets, os
from http.server import HTTPServer, BaseHTTPRequestHandler


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if (
            self.path != "/run"
            or self.headers.get("Origin")
            or not secrets.compare_digest(
                self.headers.get("Authorization", ""), "Bearer " + token
            )
        ):
            self.send_error(403)
            return
        try:
            self.connection.settimeout(10)
            size = int(self.headers["Content-Length"])
            if not 0 < size <= 100000:
                raise ValueError()
            result = json.dumps(invoke(json.loads(self.rfile.read(size)))).encode()
        except Exception as e:
            self.send_error(400, type(e).__name__)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(result)


if __name__ == "__main__":
    token = os.environ["LOCAL_API_KEY"]
    if len(token) < 24:
        raise ValueError("Set a long random LOCAL_API_KEY")
    HTTPServer(("127.0.0.1", 18763), Handler).serve_forever()
