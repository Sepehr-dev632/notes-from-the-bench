"""Writes example_before.json, example_after.json and example.svg. The board is invented."""
import json


def chip(x, y):                 # small two-pad part, standing
    return {"side": "top", "pads": [[x, y - 0.5, 0.6, 0.6, 0], [x, y + 0.5, 0.6, 0.6, 0]]}


def board(y, r3x):
    pins = [[2.54 * k, 0, 1.6, 1.6, 0, "through"] for k in range(4)]
    return {"parts": {"J1": {"side": "top", "tall": True, "body": [3.81, 0, 10.16, 2.54, 0], "pads": pins},
                      "R1": chip(1.27, y), "R2": chip(3.81, y), "R3": chip(r3x, y)}}


def draw(b, dx, title):         # both pictures use the same scale: 20 units = 1 mm
    def box(r, look):
        x, y, w, h = r[:4]
        return f'<rect x="{dx + 20 * (x - w / 2):.1f}" y="{100 - 20 * (y + h / 2):.1f}" width="{20 * w:.1f}" height="{20 * h:.1f}" {look}/>'
    parts = b["parts"].values()
    return ([f'<text x="{dx + 76}" y="16" text-anchor="middle" font-family="sans-serif" font-size="14" fill="#222">{title}</text>']
            + [box(p["body"], 'fill="#bbb"') for p in parts if "body" in p]
            + [box(d, 'fill="#c60" fill-opacity="0.75"') for p in parts for d in p["pads"]])


pictures = []
for name, b in (("before", board(2.8, 6.35)), ("after", board(1.9, 6.4))):
    pictures += draw(b, 60 + 280 * len(pictures[:1]), name)
    with open(f"example_{name}.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(b, f, indent=1)
        f.write("\n")
with open("example.svg", "w", encoding="utf-8", newline="\n") as f:
    f.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 552 145">\n<rect width="552" height="145" fill="#fff"/>\n'
            + "\n".join(pictures) + "\n</svg>\n")
