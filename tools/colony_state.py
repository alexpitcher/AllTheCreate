"""Temporary: print what the colony mods saved in the disposable test world."""
import gzip, pathlib, re, struct, sys, zlib

def nbt(data):
    pos = 0
    def take(fmt):
        nonlocal pos
        v = struct.unpack_from(">" + fmt, data, pos); pos += struct.calcsize(">" + fmt)
        return v[0]
    def text():
        nonlocal pos
        n = take("H"); s = data[pos:pos + n].decode("utf-8", "replace"); pos += n
        return s
    def value(t):
        nonlocal pos
        if t in (1, 2, 3, 4, 5, 6): return take("bhiqfd"[t - 1])
        if t == 8: return text()
        if t in (7, 11, 12):
            return [take({7: "b", 11: "i", 12: "q"}[t]) for _ in range(take("i"))]
        if t == 9:
            k = take("b"); return [value(k) for _ in range(take("i"))]
        out = {}
        while (k := take("b")):
            name = text(); out[name] = value(k)
        return out
    t = take("b"); text()
    return value(t)

game = pathlib.Path(sys.argv[1])
print("== files", *sorted(str(p.relative_to(game)) for p in (game / "world").rglob("*") if p.is_file() and re.search("colon|autopilot|warn", str(p), re.I)), sep="\n")
for p in sorted((game / "world").rglob("*.dat")):
    if not re.search("colon|autopilot", str(p), re.I): continue
    raw = p.read_bytes()
    try:
        d = nbt(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
    except Exception as e:
        print("==", p, "unreadable:", e); continue
    def show(x, path=""):
        if isinstance(x, dict):
            for k, v in x.items(): show(v, f"{path}.{k}")
        elif isinstance(x, list) and x and isinstance(x[0], dict):
            for i, v in enumerate(x[:6]): show(v, f"{path}[{i}]")
        elif "minecolon" not in str(p) or re.search("owner|perm|player|abandon|name|dimension", path, re.I):
            print(path, "=", str(x)[:200])
    print("==", p.relative_to(game)); show(d)
def keys(x, path="", depth=0):
    if isinstance(x, dict):
        for k, v in x.items():
            print("KEY", f"{path}.{k}", type(v).__name__, str(v)[:120])
            if depth < 1: keys(v, f"{path}.{k}", depth + 1)
for p in (game / "world/minecolonies").rglob("colony*.dat"):
    raw = p.read_bytes(); d = nbt(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
    print("== all keys of", p.relative_to(game)); keys(d)
    print("MENTIONS", re.findall(r".{60}(?:auton|shadow).{60}", str(d), re.I)[:10])
for p in sorted([*game.glob("config/**/*"), *game.glob("world/serverconfig/*")]):
    if p.is_file() and re.search("autonomous|autopilot", str(p), re.I):
        print("==", p.relative_to(game)); print(p.read_text(errors="replace")[:6000])
