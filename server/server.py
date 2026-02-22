import http.server
import re
import socketserver
import time
import subprocess
import os
import signal

PORT = 9000
SAVE_DIR = "."   # current directory, or change to "/tmp" etc.

def _get_pids_on_port(port: int) -> set[int]:
    """Collect PIDs listening on the given TCP port using multiple tools."""
    pids = set()

    # 1. lsof (common on macOS/Linux)
    try:
        result = subprocess.run(
            ["lsof", "-ti", f"tcp:{port}"],
            capture_output=True,
            text=True,
            check=False,
        )
        for line in result.stdout.splitlines():
            line = line.strip()
            if line.isdigit():
                pids.add(int(line))
    except FileNotFoundError:
        pass

    # 2. ss (Linux, usually available)
    if not pids:
        try:
            result = subprocess.run(
                ["ss", "-tlnp"],
                capture_output=True,
                text=True,
                check=False,
            )
            port_str = f":{port}"
            for line in result.stdout.splitlines():
                if port_str in line:
                    for m in re.finditer(r"pid=(\d+)", line):
                        pids.add(int(m.group(1)))
        except FileNotFoundError:
            pass

    # 3. netstat (fallback)
    if not pids:
        try:
            result = subprocess.run(
                ["netstat", "-tlnp"],
                capture_output=True,
                text=True,
                check=False,
            )
            port_str = f":{port}"
            for line in result.stdout.splitlines():
                if port_str in line:
                    m = re.search(r"\s+(\d+)/", line)
                    if m:
                        pids.add(int(m.group(1)))
        except FileNotFoundError:
            pass

    return pids


def kill_process_on_port(port: int) -> None:
    """Kill all processes listening on the given TCP port."""
    pids = _get_pids_on_port(port)
    killed = set()

    for pid in pids:
        try:
            os.kill(pid, signal.SIGKILL)
            killed.add(pid)
        except (ProcessLookupError, PermissionError):
            pass

    # Fallback: fuser -k (Linux, kills directly)
    if not killed:
        try:
            r = subprocess.run(
                ["fuser", "-k", f"{port}/tcp"],
                capture_output=True,
                text=True,
                check=False,
            )
            if r.returncode == 0:
                print(f"Killed process(es) on port {port} via fuser")
                killed.add(-1)  # mark that we tried
        except FileNotFoundError:
            pass

    if killed and -1 not in killed:
        print(f"Killed process(es) on port {port}: {sorted(killed)}")

class Handler(http.server.SimpleHTTPRequestHandler):
    def do_POST(self):
        content_length = int(self.headers['Content-Length'])
        post_data = self.rfile.read(content_length)

        try:
            text = post_data.decode("utf-8", errors="replace")
            print(f"Received {len(text)} chars from {self.client_address}")
        except Exception:
            print(f"Received {len(post_data)} raw bytes")

        ts = int(time.time())
        filename = f"received_{ts}.dat"
        path = f"{SAVE_DIR}/{filename}"
        try:
            with open(path, "wb") as f:
                f.write(post_data)
            print(f"Saved to {path}")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(f"OK - saved as {filename}".encode())
        except Exception as e:
            print(f"Save failed: {e}")
            self.send_response(500)
            self.end_headers()
            self.wfile.write(b"Server save error")

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"Use POST to send data")

# Kill anything already using the port BEFORE starting the server
kill_process_on_port(PORT)
time.sleep(0.5)  # Allow port to be released

# Allow binding even if port is in TIME_WAIT from a recent kill
socketserver.TCPServer.allow_reuse_address = True

with socketserver.TCPServer(("", PORT), Handler) as httpd:
    print(f"Serving on http://0.0.0.0:{PORT}")
    httpd.serve_forever()