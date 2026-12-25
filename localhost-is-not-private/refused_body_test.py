#!/usr/bin/env python3
"""Does a refused request leave its body behind on the connection? Standard library only. MIT license.

Starts two small servers of its own on 127.0.0.1, one without and one with the repair, and sends each
the same bytes. The body of the refused request holds a harmless second request. To test your own
server, call probe(port, path) with a path that changes nothing. Use it on your own programs only.
"""
import http.server
import socket
import threading


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"                       # keeps the connection open
    repaired = False

    def allowed(self):
        me = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get("Host") != me or self.headers.get("Origin") not in (None, f"http://{me}"):
            return False
        return not self.repaired or self.headers.get("Sec-Fetch-Site") in (None, "none", "same-origin")

    def reply(self, code):
        self.send_response(code)
        self.send_header("Content-Length", "3")
        has_body = self.headers.get("Content-Length") or self.headers.get("Transfer-Encoding")
        if self.repaired and (code == 403 or has_body):
            self.send_header("Connection", "close")     # also sets self.close_connection
        self.end_headers()
        self.wfile.write(b"ok\n")

    def do_GET(self):
        self.reply(200 if self.allowed() else 403)

    do_POST = do_GET                                    # the body is never read: this is the fault

    def log_message(self, *args):
        pass


class Repaired(Handler):
    repaired = True


def probe(port, path="/api/ping"):
    """Send one request with a foreign Origin, return the status codes of all answers."""
    host = f"Host: 127.0.0.1:{port}\r\n"
    body = f"GET {path} HTTP/1.1\r\n{host}Connection: close\r\n\r\n"
    head = (f"POST {path} HTTP/1.1\r\n{host}Origin: http://example.org\r\n"
            f"Content-Type: text/plain\r\nContent-Length: {len(body)}\r\n\r\n")
    codes = []
    with socket.create_connection(("127.0.0.1", port), timeout=3) as s:
        s.sendall((head + body).encode())
        answers = s.makefile("rb")
        try:
            while line := answers.readline():
                codes.append(int(line.split()[1]))
                size = 0
                while (h := answers.readline()).strip():
                    if h.lower().startswith(b"content-length:"):
                        size = int(h.split(b":")[1])
                answers.read(size)
        except (TimeoutError, ConnectionError):
            pass                                        # no more answers
    return codes


if __name__ == "__main__":
    for name, handler, expected in (("without repair", Handler, [403, 200]), ("with repair", Repaired, [403])):
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            codes = probe(server.server_port)
            server.shutdown()
        print(f"{name}: {codes}")
        assert codes == expected
