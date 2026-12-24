#!/usr/bin/python3
"""TEST ONLY. Runs commands sent by tools/vm-lab/lab.py: one JSON object per line, both ways."""
import json
import os
import subprocess
import time

PORT = "/dev/virtio-ports/rudramos.lab"

while not os.path.exists(PORT):
    time.sleep(0.5)
fd = os.open(PORT, os.O_RDWR)
buf = b""
while True:
    data = os.read(fd, 65536)
    if not data:  # nobody connected on the host side
        time.sleep(0.2)
        continue
    buf += data
    while b"\n" in buf:
        line, buf = buf.split(b"\n", 1)
        try:
            req = json.loads(line)
        except ValueError:
            continue
        try:
            p = subprocess.run(["/bin/bash", "-c", req["cmd"]], input=req.get("stdin", ""), text=True, errors="replace",
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=req.get("timeout", 60))
            res = {"id": req["id"], "rc": p.returncode, "out": p.stdout}
        except subprocess.TimeoutExpired as e:
            out = e.stdout or b""
            res = {"id": req["id"], "rc": 124, "out": out.decode(errors="replace") if isinstance(out, bytes) else out}
        msg = json.dumps(res).encode() + b"\n"
        while msg:
            msg = msg[os.write(fd, msg):]
