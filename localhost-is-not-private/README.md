# A tool on 127.0.0.1 is not private

**TL;DR**

- Any web site open in your browser can try to send requests to a server on your own computer. Listening on 127.0.0.1 keeps other computers out, not other tabs.
- We checked `Host` and `Origin` and answered 403. A foreign page could still get a command through, because the refused request left its body on the open connection.
- Repair: answer `Connection: close` whenever you refuse a request or it has a body.
- Files from strangers are the second way in. Rebuild their data from a list of allowed keys.

This comes from a review of a small local viewer of ours: Python `http.server` and a page in the browser. Many hobby tools are built like this.

## The check we had

A page from another site cannot normally read the answer of your server. But the request arrives, and a request can already do something: open a file, start a job.

So the server compared two headers and answered 403 if they were wrong:

- `Host` must be our own address and port. This stops foreign names that point to 127.0.0.1.
- `Origin` must be missing or our own.

Chrome has started to [ask the user](https://developer.chrome.com/blog/local-network-access) before a site may reach local addresses. That helps, but your server should not depend on it.

## The hole: a refused request with a body

The server sent the 403 **without reading the body** of the request. With HTTP/1.1 the connection stays open for the next request. So the unread body was still waiting there, and the server read it as the next request.

What a page puts into the body of a plain-text POST is its own choice. It can be a complete second request, with the right `Host` and no `Origin`. That one passes both checks, and the server runs it.

| Bytes sent | Answers before the repair | Answers after it |
|---|---|---|
| One foreign POST, its body holds a second request | 403, then **200** | 403 |

Measured with a raw socket. In the browser you would see only the 403, and it looks as if everything works.

## The repair

```python
def reply(self, code, data):
    self.send_response(code)
    self.send_header("Content-Length", str(len(data)))
    has_body = self.headers.get("Content-Length") or self.headers.get("Transfer-Encoding")
    if code == 403 or has_body:
        self.send_header("Connection", "close")
    self.end_headers()
    self.wfile.write(data)
```

In `http.server`, `send_header("Connection", "close")` also sets `self.close_connection`. The server then really closes, and the rest of the bytes is never parsed.

Second layer, for everything below `/api/`: browsers send [`Sec-Fetch-Site`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Sec-Fetch-Site), and a page cannot change it. If the header is there, it must be `none` or `same-origin`.

[`refused_body_test.py`](refused_body_test.py) starts two small servers of its own and shows the difference:

```
$ python refused_body_test.py
without repair: [403, 200]
with repair: [403]
```

For your own program, call `probe(port, path)` with a path that changes nothing. More than one answer means that the body was read as a request.

## The second way in: a file from a stranger

The viewer opens project files, and people share those. One file carried a JSON with numbers for a 3D model. One of these fields went into `innerHTML` unchecked. We expected a number, but nothing forced it to be one. Text in that place becomes part of the page, and the page may use the whole API.

- **Rebuild, do not clean.** Make a new object from a fixed list of keys. Accept only finite numbers and base64 strings. Drop everything else.
- **Use `textContent`** where you want text. (General advice.)
- **Add a [Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy)** as a second wall. Our page has one inline script block, an import map. The server computes its sha256 when it serves the page and allows exactly this block. The hash can then never be out of date.

```python
def numbers_only(raw, keys):
    ok = lambda v: type(v) in (int, float) and math.isfinite(v)
    return {k: raw[k] for k in keys if k in raw and ok(raw[k])}
```

## Three smaller ones

| Fault | Repair |
|---|---|
| A model path in a file begins with `//`. On Windows, only asking whether that file exists contacts a foreign computer | Refuse such paths, with `/` and `\`, **before** `isfile()` |
| Python's `HTTPServer` sets `allow_reuse_address`. On Windows, two programs can then share one port without an error | Set it to `False` in your server class |
| A zip of 228 KB unpacked to 240 MB | Count the bytes while reading, stop at a limit |

## What the review gave

A reader who had not written the code found 20 real faults, two of them security holes. All our own tests had passed before.

That is no surprise afterwards. Tests by the author check what the author thought of. We had tested that a foreign request gets a 403. Nobody had asked what happens **after** the 403.

## Checklist

- [ ] Server listens on 127.0.0.1, not on all addresses
- [ ] `Host` and `Origin` checked on every request, GET too
- [ ] Refused requests and requests with a body close the connection
- [ ] `Sec-Fetch-Site` checked for the API
- [ ] Raw-socket test gives exactly one answer
- [ ] No data from a file reaches `innerHTML`; allowed keys only
- [ ] Content-Security-Policy is set
- [ ] Paths from files refused if they point to another computer
- [ ] Limit on unpacked size
- [ ] Somebody else has read the code

## Limits

- One tool, one review. This is not a complete security guide.
- These checks do not protect against other programs on the same computer. They can send any header they like. For that you need a secret token.
- [`http.server`](https://docs.python.org/3/library/http.server.html) is not recommended for production by its own documentation. For a local tool we accept that; do not put it on the internet.
