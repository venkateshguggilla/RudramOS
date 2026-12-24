#!/usr/bin/python3
"""TEST ONLY: a security key (U2F over USB HID) in software, always "touched", for the VM lab.

Usage: softkey.py FOLDER   (its key and certificate are made there the first time). Needs root (uhid).
"""
import hashlib
import os
import struct
import subprocess
import sys

DIR = sys.argv[1]
KEY, CERT = f"{DIR}/key.pem", f"{DIR}/cert.der"
if not os.path.exists(CERT):
    os.makedirs(DIR, exist_ok=True)
    subprocess.run(["openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", KEY], check=True)
    subprocess.run(["openssl", "req", "-new", "-x509", "-key", KEY, "-subj", "/CN=lab key", "-days", "30",
                    "-outform", "DER", "-out", CERT], check=True)
PUB = subprocess.run(["openssl", "ec", "-in", KEY, "-pubout", "-outform", "DER"], check=True, capture_output=True).stdout[-65:]
HANDLE = hashlib.sha512(PUB).digest()
counter = int.from_bytes(os.urandom(2), "big")


def sign(data: bytes) -> bytes:
    return subprocess.run(["openssl", "dgst", "-sha256", "-sign", KEY], input=data, check=True, capture_output=True).stdout


def apdu(m: bytes) -> bytes:
    global counter
    ins, p1, body = m[1], m[2], m[7:7 + struct.unpack(">H", m[5:7])[0]] if len(m) > 7 else b""
    if ins == 3:
        return b"U2F_V2\x90\x00"
    if ins == 1 and len(body) == 64:
        chal, app = body[:32], body[32:]
        return (b"\x05" + PUB + bytes([len(HANDLE)]) + HANDLE + open(CERT, "rb").read()
                + sign(b"\0" + app + chal + HANDLE + PUB) + b"\x90\x00")
    if ins == 2 and len(body) >= 65:
        chal, app, handle = body[:32], body[32:64], body[65:65 + body[64]]
        if handle != HANDLE:
            return b"\x6a\x80"
        if p1 == 7:
            return b"\x69\x85"
        counter += 1
        head = b"\x01" + struct.pack(">I", counter)
        return head + sign(app + head + chal) + b"\x90\x00"
    return b"\x6d\x00"


RD = bytes.fromhex("06d0f10901a1010920150026ff007508954081020921150026ff00750895409102c0")
fd = os.open("/dev/uhid", os.O_RDWR)
os.write(fd, struct.pack("<I128s64s64sHHIIII", 11, b"RudramOS lab key", b"", b"", len(RD), 3, 0x1050, 0x0120, 1, 0) + RD.ljust(4096, b"\0"))


def send(cid: bytes, cmd: int, data: bytes) -> None:
    packets = [cid + bytes([0x80 | cmd]) + struct.pack(">H", len(data)) + data[:57]]
    rest, seq = data[57:], 0
    while rest:
        packets.append(cid + bytes([seq]) + rest[:59])
        rest, seq = rest[59:], seq + 1
    for p in packets:
        os.write(fd, struct.pack("<IH", 12, 64) + p.ljust(64, b"\0"))


cid, cmd, want, data = b"", 0, 0, b""
while True:
    ev = os.read(fd, 4400)
    if struct.unpack("<I", ev[:4])[0] != 6:
        continue
    size = struct.unpack("<H", ev[4100:4102])[0]
    r = ev[4:4 + size]
    if size == 65:
        r = r[1:]
    if r[4] & 0x80:
        cid, cmd, want, data = r[:4], r[4] & 0x7F, struct.unpack(">H", r[5:7])[0], r[7:]
    else:
        data += r[5:]
    if len(data) < want:
        continue
    msg, data = data[:want], b""
    if cmd == 6:
        send(cid, 6, msg[:8] + b"\0\0\0\x01" + b"\x02\x01\x00\x00\x00")
    elif cmd == 3:
        send(cid, 3, apdu(msg))
    elif cmd == 1:
        send(cid, 1, msg)
    want = 1 << 30
