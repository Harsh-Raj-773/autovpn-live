#!/usr/bin/env python3
"""Keep only the auto-ovpn servers that answer right now.

Downloads the latest configs from github.com/9xN/auto-ovpn, sends each server
a real OpenVPN handshake hello (works for TCP and UDP), and writes only the
servers that reply into ./configs, plus README.md and live.json.

Standard library only. Usage: python3 prune.py [--src DIR] [--out DIR]
"""
import argparse, concurrent.futures as cf, io, json, os, re, shutil, socket
import struct, sys, time, urllib.request, zipfile

SRC_ZIP = "https://codeload.github.com/9xN/auto-ovpn/zip/refs/heads/main"
TIMEOUT = 5      # seconds per attempt
ATTEMPTS = 2     # a server must fail every attempt to be dropped
WORKERS = 32


def hello():
    # P_CONTROL_HARD_RESET_CLIENT_V2 (opcode 7, key id 0), random session id,
    # empty ack list, packet id 0. No tls-auth in these configs, so this is valid.
    return bytes([7 << 3]) + os.urandom(8) + b"\x00" + struct.pack(">I", 0)


def is_server_reset(b):
    # Server must answer with P_CONTROL_HARD_RESET_SERVER_V2 (opcode 8).
    return len(b) > 0 and b[0] >> 3 == 8


def probe_once(host, port, proto):
    t0 = time.monotonic()
    if proto.startswith("tcp"):
        with socket.create_connection((host, port), timeout=TIMEOUT) as s:
            p = hello()
            s.sendall(struct.pack(">H", len(p)) + p)
            data = b""
            while len(data) < 3:
                chunk = s.recv(64)
                if not chunk:
                    break
                data += chunk
            ok = len(data) >= 3 and is_server_reset(data[2:])
    else:
        fam = socket.getaddrinfo(host, port, type=socket.SOCK_DGRAM)[0]
        with socket.socket(fam[0], socket.SOCK_DGRAM) as s:
            s.settimeout(TIMEOUT)
            s.sendto(hello(), fam[4])
            data, _ = s.recvfrom(2048)
            ok = is_server_reset(data)
    return ok, round((time.monotonic() - t0) * 1000)


def probe(cfg):
    last = "no reply"
    for _ in range(ATTEMPTS):
        try:
            ok, ms = probe_once(cfg["host"], cfg["port"], cfg["proto"])
            if ok:
                return dict(cfg, alive=True, ms=ms)
            last = "not an OpenVPN server reply"
        except Exception as e:  # timeout, refused, reset...
            last = type(e).__name__
    return dict(cfg, alive=False, error=last)


def parse(path):
    text = open(path, encoding="utf-8", errors="replace").read()
    proto = re.search(r"^\s*proto\s+(\S+)", text, re.M)
    remote = re.search(r"^\s*remote\s+(\S+)\s+(\d+)", text, re.M)
    if not remote:
        return None
    return {"file": os.path.basename(path), "path": path,
            "proto": (proto.group(1) if proto else "udp").lower(),
            "host": remote.group(1), "port": int(remote.group(2))}


def load_meta(src):
    """Map config file name -> country/speed info from the upstream data.json."""
    try:
        data = json.load(open(os.path.join(src, "json", "data.json")))[0]
        servers = sorted(data["servers"], key=lambda s: -int(s["score"]))
        return {f"server_{i}_{s['countryshort']}.ovpn": s for i, s in enumerate(servers)}
    except Exception:
        return {}


def fetch_upstream(dest):
    with urllib.request.urlopen(SRC_ZIP, timeout=60) as r:
        zf = zipfile.ZipFile(io.BytesIO(r.read()))
    root = zf.namelist()[0].split("/")[0]
    for name in zf.namelist():
        if name.startswith(f"{root}/configs/") and name.endswith(".ovpn") or name == f"{root}/json/data.json":
            target = os.path.join(dest, name[len(root) + 1:])
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "wb") as f:
                f.write(zf.read(name))
    return dest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", help="local copy of auto-ovpn (default: download it)")
    ap.add_argument("--out", default=".", help="where to write configs/, README.md, live.json")
    a = ap.parse_args()

    src = a.src or fetch_upstream(os.path.join(a.out, ".upstream"))
    cfgs = [c for c in (parse(os.path.join(src, "configs", f))
                        for f in sorted(os.listdir(os.path.join(src, "configs"))) if f.endswith(".ovpn")) if c]
    meta = load_meta(src)
    print(f"Checking {len(cfgs)} servers...", flush=True)
    with cf.ThreadPoolExecutor(WORKERS) as ex:
        results = list(ex.map(probe, cfgs))
    live = sorted((r for r in results if r["alive"]), key=lambda r: r["ms"])
    dead = [r for r in results if not r["alive"]]

    if not live:  # probably no internet yet; keep the previous list instead of wiping it
        print("No server answered. Keeping the previous list.")
        if not a.src:
            shutil.rmtree(src, ignore_errors=True)
        return 1

    out_cfg = os.path.join(a.out, "configs")
    shutil.rmtree(out_cfg, ignore_errors=True)
    os.makedirs(out_cfg)
    for r in live:
        shutil.copy(r["path"], os.path.join(out_cfg, r["file"]))

    now = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
    strip = lambda r: {k: v for k, v in r.items() if k != "path"}
    json.dump({"checked_at": now, "live": [strip(r) for r in live], "dead": [strip(r) for r in dead]},
              open(os.path.join(a.out, "live.json"), "w"), indent=2)

    rows = []
    for r in live:
        m = meta.get(r["file"], {})
        speed = f"{int(m['speed']) / 1e6:.1f} Mbps" if m.get("speed") else "?"
        rows.append(f"| [{r['file']}](./configs/{r['file']}) | {m.get('countrylong', '?')} | "
                    f"{r['proto'].upper()} {r['port']} | {r['ms']} ms | {speed} |")
    here = os.path.dirname(os.path.abspath(__file__))
    tpl = os.path.join(here, "README.template.md")
    readme = open(tpl).read() if os.path.exists(tpl) else "{TABLE}"
    table = (f"**{len(live)} live / {len(dead)} dead removed** — checked {now}\n\n"
             "| Config | Country | Protocol | Handshake time (from checker) | Upstream speed |\n"
             "|---|---|---|---|---|\n" + "\n".join(rows) + "\n")
    open(os.path.join(a.out, "README.md"), "w").write(readme.replace("{TABLE}", table))
    if not a.src:
        shutil.rmtree(src, ignore_errors=True)
    print(f"Live: {len(live)}  Dead (removed): {len(dead)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
