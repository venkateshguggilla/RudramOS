#!/usr/bin/env python3
"""RudramOS virtual PC lab: boots an installed image in QEMU and scans it, or breaks it on purpose
and checks the documented way back. Run by .github/workflows/vm-lab.yml, as root.

Usage: lab.py selftest|scan|tpm|admin|update|login|perf WORK_DIR OUT_DIR
"""
from __future__ import annotations

import json
import os
import re
import shutil
import socket
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
WORK, OUT = sys.argv[2], sys.argv[3]
PASSPHRASE = open(os.path.join(HERE, "passphrase")).read()
USER, PASSWORD = "demo", "lab-password-1"
HOST_IP = "10.77.0.1"
results: list[tuple[bool, str]] = []


def log(text: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {text}", flush=True)


def check(ok: bool, text: str) -> bool:
    results.append((bool(ok), text))
    log(("PASS  " if ok else "FAIL  ") + text)
    return bool(ok)


def host(cmd: str, timeout: int = 300, stdin: str = "") -> tuple[int, str]:
    p = subprocess.run(["bash", "-c", cmd], input=stdin, text=True, errors="replace", timeout=timeout,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.returncode, p.stdout


KEYS = {" ": "spc", "-": "minus", ".": "dot", "/": "slash", "=": "equal", "\n": "ret"}


class VM:
    """One power-on of the PC. tpm: folder with the emulated TPM's state; vars: UEFI settings file."""

    n = 0

    def __init__(self, tpm: str = "tpm", vars_file: str = "vars.fd"):
        VM.n += 1
        self.dir = os.path.join(WORK, f"run{VM.n}")
        os.makedirs(self.dir)
        tpm_dir, self.vars = os.path.join(WORK, tpm), os.path.join(WORK, vars_file)
        os.makedirs(tpm_dir, exist_ok=True)
        if not os.path.exists(self.vars):
            shutil.copy("/usr/share/OVMF/OVMF_VARS_4M.fd", self.vars)
        sock = lambda n: os.path.join(self.dir, n)  # noqa: E731
        self.swtpm = subprocess.Popen(["swtpm", "socket", "--tpm2", "--tpmstate", f"dir={tpm_dir}",
                                       "--ctrl", f"type=unixio,path={sock('tpm')}", "--flags", "startup-clear"])
        end = time.time() + 15
        while not os.path.exists(sock("tpm")):
            if self.swtpm.poll() is not None or time.time() > end:
                raise RuntimeError("the emulated TPM did not start")
            time.sleep(0.1)
        self.qemu = subprocess.Popen([
            "qemu-system-x86_64", "-machine", "q35,accel=kvm,smm=off", "-cpu", "host", "-smp", "4", "-m", "7168",
            "-drive", "if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd",
            "-drive", f"if=pflash,format=raw,file={self.vars}",
            "-drive", f"file={WORK}/disk.raw,format=raw,if=virtio,cache=unsafe,discard=unmap",
            "-chardev", f"socket,id=chrtpm,path={sock('tpm')}", "-tpmdev", "emulator,id=tpm0,chardev=chrtpm",
            "-device", "tpm-crb,tpmdev=tpm0",
            "-netdev", "tap,id=n0,ifname=labtap,script=no,downscript=no",
            "-device", "virtio-net-pci,netdev=n0,mac=52:54:00:77:00:02",
            "-device", "virtio-serial-pci", "-chardev", f"socket,id=agent,path={sock('agent')},server=on,wait=off",
            "-device", "virtserialport,chardev=agent,name=rudramos.lab",
            "-device", "virtio-rng-pci", "-vga", "none", "-device", "virtio-vga,xres=1280,yres=800", "-display", "none",
            "-serial", f"file:{OUT}/serial-{VM.n}.log",
            "-qmp", f"unix:{sock('qmp')},server=on,wait=off"])
        while not (os.path.exists(sock("agent")) and os.path.exists(sock("qmp"))):
            if self.qemu.poll() is not None or time.time() > end + 15:
                raise RuntimeError("QEMU did not start")
            time.sleep(0.1)
        self.q = socket.socket(socket.AF_UNIX)
        self.q.connect(sock("qmp"))
        self.qf = self.q.makefile("r")
        self.qf.readline()
        self.qmp("qmp_capabilities")
        self.a = socket.socket(socket.AF_UNIX)
        self.a.connect(sock("agent"))
        self.abuf, self.seq, self.t0 = b"", 0, time.time()

    def qmp(self, execute: str, **args):
        self.q.sendall(json.dumps({"execute": execute, "arguments": args}).encode() + b"\n")
        while True:
            r = json.loads(self.qf.readline())
            if "return" in r or "error" in r:
                if "error" in r:
                    log(f"qmp {execute}: {r['error']}")
                return r.get("return")

    def shot(self, name: str) -> None:
        self.qmp("screendump", filename=os.path.join(OUT, name + ".png"), format="png")
        time.sleep(0.5)

    def key(self, *keys: str) -> None:
        self.qmp("send-key", keys=[{"type": "qcode", "data": k} for k in keys], **{"hold-time": 40})
        time.sleep(0.09)

    def type(self, text: str) -> None:
        for c in text:
            k = KEYS.get(c, c.lower())
            self.key(*(["shift", k] if c.isupper() else [k]))

    def _call(self, cmd: str, timeout: float, stdin: str = "") -> dict | None:
        self.seq += 1
        self.a.sendall(json.dumps({"id": self.seq, "cmd": cmd, "stdin": stdin, "timeout": timeout}).encode() + b"\n")
        end = time.time() + timeout + 5
        while time.time() < end:
            self.a.settimeout(max(0.1, end - time.time()))
            try:
                data = self.a.recv(65536)
            except TimeoutError:
                break
            if not data:
                break
            self.abuf += data
            while b"\n" in self.abuf:
                line, self.abuf = self.abuf.split(b"\n", 1)
                r = json.loads(line)
                if r["id"] == self.seq:
                    return r
        return None

    def up(self, timeout: float) -> bool:
        """True once RudramOS has started far enough to run services."""
        end = time.time() + timeout
        while time.time() < end and self.qemu.poll() is None:
            self.seq += 1
            try:
                self.a.sendall(json.dumps({"id": self.seq, "cmd": "true", "timeout": 5}).encode() + b"\n")
                self.a.settimeout(3)
                data = self.a.recv(65536)
                if data:
                    log(f"started after {time.time() - self.t0:.0f} s")
                    time.sleep(1)
                    self.a.setblocking(False)  # drop answers to the other knocks
                    try:
                        while self.a.recv(65536):
                            pass
                    except BlockingIOError:
                        pass
                    self.abuf = b""
                    return True
            except TimeoutError:
                pass
        return False

    def sh(self, cmd: str, timeout: float = 60, stdin: str = "", quiet: bool = False) -> tuple[int, str]:
        r = self._call(cmd, timeout, stdin)
        if r is None:
            log(f"$ {cmd[:120]} -> no answer")
            return 255, ""
        if not quiet:
            log(f"$ {cmd[:200]} -> {r['rc']}\n" + "\n".join("    " + ln for ln in r["out"].strip().splitlines()[-40:]))
        return r["rc"], r["out"]

    def off(self) -> None:
        """Shut down normally."""
        self.sh("systemctl --no-block poweroff", 10, quiet=True)
        try:
            self.qemu.wait(100)
        except subprocess.TimeoutExpired:
            log("slow shutdown, pulling the plug")
        self.kill()

    def kill(self) -> None:
        """Hold the power button."""
        if self.qemu.poll() is None:
            self.qemu.kill()
            self.qemu.wait()
        self.swtpm.terminate()
        self.swtpm.wait()

    def unlock(self, secret: str, name: str, wait: float = 35) -> bool:
        """The drive should ask: nothing starts by itself, then the secret starts it."""
        asked = not self.up(wait)
        self.shot(name)
        if not asked:
            return False
        for _ in range(3):
            self.type(secret + "\n")
            if self.up(45):
                return True
            self.shot(name + "-retry")
        return False


def network_up() -> None:
    host(f"""ip link show labbr >/dev/null 2>&1 || {{
      ip link add labbr type bridge; ip addr add {HOST_IP}/24 dev labbr; ip link set labbr up
      ip tuntap add labtap mode tap; ip link set labtap master labbr up
      dnsmasq --interface=labbr --bind-interfaces --port=0 --dhcp-range=10.77.0.50,10.77.0.60,1h --dhcp-option=3 --dhcp-option=6
    }}""")


def add_user(vm: VM) -> None:
    vm.sh(f"useradd -m -G wheel {USER}; echo '{USER}:{PASSWORD}' | chpasswd; "
          f"install -d -o {USER} -g {USER} /var/home/{USER}/.config; "
          f"touch /var/home/{USER}/.config/gnome-initial-setup-done; chown -R {USER}: /var/home/{USER}/.config; id {USER}")


def selftest() -> None:
    """The emulated PC powers on at all (with an empty drive), before the long installation."""
    host(f"mkdir -p {WORK}; truncate -s 1M {WORK}/disk.raw")
    vm = VM()
    time.sleep(6)
    vm.shot("00-selftest")
    check(vm.qemu.poll() is None, "virtual PC powers on")
    vm.kill()
    host(f"rm -rf {WORK}/disk.raw {WORK}/tpm {WORK}/vars.fd {WORK}/run1")


# ---------------------------------------------------------------- scan

def nmap(args: str, target: str) -> dict[str, dict[int, str]]:
    rc, xml = host(f"nmap -Pn -n {args} -oX - {target}", 600)
    import xml.etree.ElementTree as ET
    out: dict[str, dict[int, str]] = {"tcp": {}, "udp": {}, "default": {}}
    root = ET.fromstring(xml[xml.index("<?xml"):])
    for p in root.iter("port"):
        out[p.get("protocol")][int(p.get("portid"))] = p.find("state").get("state")
    for e in root.iter("extraports"):
        out["default"][len(out["default"])] = f"{e.get('count')} {e.get('state')}"
    return out


TCP = "-sS -p- --max-retries 1 --min-rate 4000"


def scan() -> None:
    vm = VM()
    check(vm.up(150), "PC starts")
    time.sleep(20)
    vm.sh("nmcli -t device; ip -br addr; pcos-network status; firewall-cmd --get-active-zones")
    vm.sh("ss -tulpnH | awk '{print $1, $5, $7}' | sort -u")
    ip = re.search(r"10\.77\.0\.\d+", vm.sh("ip -4 -br addr", quiet=True)[1]).group(0)
    ll = re.search(r"fe80::[0-9a-f:]+", vm.sh("ip -6 -br addr show scope link", quiet=True)[1])
    ll = ll.group(0) + "%labbr" if ll else None
    iface = vm.sh("nmcli -t -f DEVICE,TYPE device | grep ethernet | cut -d: -f1 | head -1", quiet=True)[1].strip()
    uuid = vm.sh(f"nmcli -g GENERAL.CON-UUID device show {iface}", quiet=True)[1].strip()
    # Programs that answer on every port a sharing service uses, so a hole in the firewall shows
    vm.sh("""cat >/run/listen.py <<'P'
import select, socket
s = []
for p in [22, 139, 445, 1716, 1739, 3389, 5353, 8080, 27036, 27037, 47820, 47821, 47825, 47830]:
    for t in (socket.SOCK_STREAM, socket.SOCK_DGRAM):
        k = socket.socket(socket.AF_INET6, t); k.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try: k.bind(("::", p))
        except OSError: continue
        if t == socket.SOCK_STREAM: k.listen()
        s.append(k)
while True:
    for k in select.select(s, [], [])[0]:
        if k.type == socket.SOCK_STREAM: k.accept()[0].close()
        else: d, a = k.recvfrom(2048); k.sendto(b"here", a)
P
systemd-run -q --unit=lab-listen python3 /run/listen.py; sleep 2; systemctl is-active lab-listen""")

    def reachable(label: str) -> dict[str, set[int]]:
        got = {"tcp": set(), "udp": set(), "answering": 0}
        for tgt, six in ((ip, ""), (ll, "-6 ")):
            if not tgt:
                continue
            t = nmap(six + TCP, tgt)
            u = nmap(
                six + "-sU -p 22,53,67,68,111,123,137,138,161,500,546,631,1194,1716,1739,1900,3389,3478,4500,5353,5355,"
                      "27031-27036,41641,47820,47821,51820 --max-retries 2", tgt)
            log(f"{label} {'IPv6' if six else 'IPv4'}: tcp {t['tcp'] or 'none listed'} {list(t['default'].values())} | udp "
                f"{ {p: s for p, s in u['udp'].items() if s != 'open|filtered'} or 'no answers'}")
            got["tcp"] |= {p for p, s in t["tcp"].items() if s != "filtered"}
            # 546: IPv6 address replies (DHCPv6) must get in from the local link, so a neighbour's probe
            # gets "closed" there. Accepted risk (docs/SECURITY_REVIEW.md); "open" would not be.
            got["udp"] |= {p for p, s in u["udp"].items() if s == "open" or (s == "closed" and not (p == 546 and six))}
            # Many "closed" ports are only counted by nmap, not listed: listed + counted must add up to
            # exactly the ranges that are open on purpose (checked by the caller)
            got["answering"] = max(got["answering"], len([s for s in t["tcp"].values() if s != "filtered"]) + sum(
                int(d.split()[0]) for d in t["default"].values() if "filtered" not in d))
        return got

    # 1. The scan itself works: with the firewall opened on purpose, the listeners show up
    vm.sh(f"firewall-cmd --zone=trusted --change-interface={iface}")
    g = reachable("CONTROL (firewall opened on purpose)")
    check({22, 1716, 47821} <= g["tcp"] and 47820 in g["udp"], "Control: the scan sees open ports when the firewall is opened on purpose")
    vm.sh("pcos-network apply; firewall-cmd --get-active-zones")
    # 2. Public
    g = reachable("PUBLIC")
    check(not g["answering"] and not g["udp"], f"Public network: no TCP or UDP port answers (IPv4 and IPv6){'' if not (g['tcp'] or g['udp']) else ' ' + str(g)}")
    check(host(f"ping -c3 -W1 {ip}")[0] != 0, "Public network: no ping answer (IPv4)")
    if ll:
        check(host(f"ping -6 -c3 -W1 {ll}")[0] != 0, "Public network: no ping answer (IPv6)")
    # 3. Home, nothing shared
    vm.sh(f"pcos-network trust {uuid} home; pcos-network status")
    g = reachable("HOME, nothing shared")
    check(not g["answering"] and not g["udp"], f"Home network, nothing shared: nothing is reachable{'' if not (g['tcp'] or g['udp']) else ' ' + str(g)}")
    # 4. Home, sharing turned on: exactly that and nothing else
    vm.sh("pcos-network share lan-share on; pcos-network status")
    g = reachable("HOME, LAN Share on")
    check(g["tcp"] == set(range(47821, 47831)) and g["udp"] <= {47820} and 47820 in g["udp"],
          f"Home network, LAN Share on: only LAN Share's ports answer {g}")
    vm.sh("pcos-network share phone on")
    g = reachable("HOME, LAN Share + phone on")
    check(1716 in g["tcp"] and g["tcp"] <= set(range(1714, 1765)) | set(range(47821, 47831)) and g["answering"] == 51 + 10,
          "Home network, phone link on too: only the phone link's and LAN Share's ports answer")
    # 5. Same sharing, network Public again
    vm.sh(f"pcos-network trust {uuid} public; pcos-network status")
    g = reachable("PUBLIC again, sharing still on")
    check(not g["answering"] and not g["udp"], "Back on a Public network with sharing still on: nothing answers")
    # 6. After a restart
    vm.off()
    vm = VM()
    check(vm.up(150), "PC restarts")
    time.sleep(20)
    g = reachable("PUBLIC after restart")
    check(not g["answering"] and not g["udp"], "After a restart: nothing answers on the Public network")
    vm.off()


# ---------------------------------------------------------------- tpm

def tpm() -> None:
    vm = VM()
    check(vm.unlock(PASSPHRASE, "01-first-start"), "First start: the drive asks, the install passphrase opens it")
    add_user(vm)
    vm.sh("pcos-disk-security status")
    rc, out = vm.sh("pcos-disk-security recovery-key --secrets-stdin --yes", 90, f"PASSWORD={PASSPHRASE}\n", quiet=True)
    m = re.search(r"\b(?:[cbdefghijklnrtuv]{8}-){7}[cbdefghijklnrtuv]{8}\b", out)
    if not check(rc == 0 and m, "Recovery key created"):
        log(out)
        return
    recovery = m.group(0)
    rc, _ = vm.sh("pcos-disk-security tpm --secrets-stdin --yes", 90, f"PASSWORD={PASSPHRASE}\n")
    check(rc == 0, "TPM unlock turned on")
    rc, _ = vm.sh("pcos-disk-security remove-passphrase --yes", 90)
    check(rc == 0, "Install passphrase removed (only TPM and recovery key left)")
    vm.off()

    vm = VM()
    check(vm.up(90), "Normal start: the TPM opens the drive, nothing to type")
    vm.off()

    vm = VM(tpm="tpm-new")
    check(vm.unlock(recovery, "02-new-tpm"), "TPM replaced (new mainboard): the drive asks, the recovery key opens it")
    rc, _ = vm.sh("pcos-disk-security reseal --secrets-stdin --yes", 90, f"PASSWORD={recovery}\n")
    check(rc == 0, "Re-seal with the recovery key")
    vm.off()
    vm = VM(tpm="tpm-new")
    check(vm.up(90), "After Re-seal: opens by itself again")
    vm.off()

    # A Secure Boot settings change, as a BIOS update makes one: the measured key lists differ (PCR 7)
    rc, out = host(f"cd {WORK} && openssl req -x509 -newkey rsa:2048 -nodes -keyout k.pem -out c.pem -subj /CN=lab -days 30 2>/dev/null && "
                   "virt-fw-vars -i vars.fd -o vars2.fd --add-db 77777777-7777-7777-7777-777777777777 c.pem")
    log(out)
    vm = VM(tpm="tpm-new", vars_file="vars2.fd")
    check(vm.unlock(recovery, "03-secure-boot-changed"), "Secure Boot settings changed: the drive asks, the recovery key opens it")
    rc, _ = vm.sh("pcos-disk-security tpm-pin --secrets-stdin --yes", 90, f"PASSWORD={recovery}\nNEWPIN=2468\n")
    check(rc == 0, "Switched to TPM + PIN with the recovery key")
    vm.off()

    vm = VM(tpm="tpm-new", vars_file="vars2.fd")
    check(vm.unlock("2468", "04-pin"), "TPM + PIN: asks for the PIN, the PIN opens it")
    vm.off()

    vm = VM(tpm="tpm-third", vars_file="vars2.fd")
    check(vm.unlock(recovery, "05-pin-new-tpm"), "TPM + PIN and the TPM is replaced: the recovery key still opens it")
    rc, out = vm.sh("pcos-disk-security reseal --secrets-stdin --yes", 90, f"PASSWORD={recovery}\nNEWPIN=1357\n")
    check(rc == 0, "Re-seal keeps TPM + PIN")
    vm.sh("pcos-disk-security status")
    vm.off()


# ---------------------------------------------------------------- admin (all security keys lost)

def sudo_works(vm: VM) -> bool:
    # sudo as the user with the right password, as in a terminal
    rc, out = vm.sh(f"runuser -u {USER} -- sudo -k -S -p '' id -u", 40, PASSWORD + "\n")
    return rc == 0 and "0" in out.split()


def admin() -> None:
    vm = VM()
    check(vm.unlock(PASSPHRASE, "01-start"), "PC starts")
    add_user(vm)
    out = vm.sh("pcos-disk-security recovery-key --secrets-stdin --yes", 90, f"PASSWORD={PASSPHRASE}\n", quiet=True)[1]
    recovery = re.search(r"\b(?:[a-z]{8}-){7}[a-z]{8}\b", out).group(0)
    check(sudo_works(vm), "Standard mode: the password is enough")
    as_admin = f"SUDO_USER={USER} pcos-admin-mode"
    rc, _ = vm.sh(f"{as_admin} strong", 40, PASSWORD + "\n")
    check(rc != 0, "Strong mode refuses to turn on without a registered key")

    # Two software security keys: "main" and "backup"
    vm.sh("modprobe uhid; cat >/run/softkey.py", stdin=open(os.path.join(HERE, "softkey.py")).read(), quiet=True)

    def plug(name: str | None) -> None:
        vm.sh("systemctl stop lab-key 2>/dev/null; sleep 1; " + (
            f"systemd-run -q --collect --unit=lab-key python3 /run/softkey.py /run/lab-{name}; sleep 3; "
            "systemctl is-active lab-key" if name else "true"), quiet=True)

    for name in ("main", "backup"):
        plug(name)
        rc, _ = vm.sh(f"{as_admin} add-key", 40)
        check(rc == 0, f"Register the {name} key")
    rc, _ = vm.sh(f"{as_admin} strong", 40, PASSWORD + "\n")
    check(rc == 0, "Strong mode turns on with the password and a key")
    check(sudo_works(vm), "Strong mode: password + backup key works")
    plug("main")
    check(sudo_works(vm), "Strong mode: password + main key works")
    plug(None)
    check(not sudo_works(vm), "Strong mode: the password without a key is refused")

    # Main key lost: use the backup key to replace it
    plug("backup")
    check(sudo_works(vm), "Main key lost: the backup key still works")
    sudo = f"runuser -u {USER} -- sudo -k -S -p ''"
    rc, _ = vm.sh(f"{sudo} pcos-admin-mode remove-keys", 40, PASSWORD + "\n")
    check(rc != 0, "Removing every key while in Strong mode is refused")
    rc, _ = vm.sh(f"{sudo} pcos-admin-mode standard", 40, PASSWORD + "\n")
    check(rc == 0, "Main key lost: back to Standard with the backup key")
    rc, _ = vm.sh(f"{sudo} pcos-admin-mode remove-keys", 40, PASSWORD + "\n")
    check(rc == 0, "The lost key is removed")
    for name in ("backup", "new"):
        plug(name)
        vm.sh(f"{as_admin} add-key", 40)
    rc, _ = vm.sh(f"{as_admin} strong", 40, PASSWORD + "\n")
    check(rc == 0 and sudo_works(vm), "Strong mode on again with the backup key and a new key")
    plug("main")
    check(not sudo_works(vm), "The lost key no longer works for anything")
    plug(None)
    vm.sh("pcos-admin-mode status")
    check(not sudo_works(vm), "Strong mode, all keys lost: the password alone doesn't work")
    vm.off()

    # README, "Lost all keys", done from another system as the installer USB's shell would
    script = os.path.join(HERE, "lost-keys-steps.sh")
    rc, out = host(f"L=$(losetup -fP --show {WORK}/disk.raw); udevadm settle; bash {script} ${{L}}p3; rc=$?; "
                   f"losetup -d $L; exit $rc", 120, recovery)
    log(out)
    check(rc == 0, "README steps from another system, drive opened with the recovery key")
    vm = VM()
    check(vm.unlock(PASSPHRASE, "02-after-reset"), "PC starts after the reset")
    check(sudo_works(vm), "The password works for admin actions again")
    out = vm.sh("pcos-admin-mode status; ls -lZ /etc/pam.d/pcos-admin /etc/pcos/admin-mode")[1]
    check("mode: standard" in out, "RudramOS shows Standard mode")
    vm.off()


# ---------------------------------------------------------------- update (an update that can't start)

def deployment(vm: VM) -> dict:
    s = json.loads(vm.sh("bootc status --format json", 60, quiet=True)[1] or "{}").get("status", {})
    return {k: ((s.get(k) or {}).get("image") or {}).get("image", {}).get("image") for k in ("booted", "staged", "rollback")}


def update() -> None:
    log("building the broken update")
    rc, out = host(f"""set -e
      printf 'FROM localhost/rudramos-lab\\nRUN rm -f /usr/lib/systemd/systemd && ln -s /nowhere /usr/lib/systemd/systemd\\n' >{WORK}/Broken
      podman build -q -t {HOST_IP}:5000/broken:latest -f {WORK}/Broken {WORK}
      podman run -d --name reg --network=host docker.io/library/registry:2
      sleep 3; podman push -q --tls-verify=false --compression-format gzip --compression-level 1 {HOST_IP}:5000/broken:latest
      podman push -q --tls-verify=false {HOST_IP}:5000/broken:latest {HOST_IP}:5000/rudramos:latest""", 900)
    if not check(rc == 0, "Broken update ready"):
        log(out[-3000:])
        return
    vm = VM()
    check(vm.up(150), "PC starts")
    vm.sh("systemctl mask --now uupd.timer 2>&1; true")
    # A server that pretends to be ghcr.io and offers an unsigned image under RudramOS's own name
    real = "ghcr.io/venkateshguggilla/rudramos"
    vm.sh(f"printf '[[registry]]\\nprefix=\"ghcr.io/venkateshguggilla\"\\nlocation=\"{HOST_IP}:5000\"\\ninsecure=true\\n"
          f"[[registry]]\\nlocation=\"{HOST_IP}:5000\"\\ninsecure=true\\n' >/etc/containers/registries.conf.d/99-lab.conf; "
          f"until curl -sf http://{HOST_IP}:5000/v2/ >/dev/null; do sleep 1; done; skopeo inspect --raw docker://{real}:latest | head -c 200")
    for how, opts in (("as the installer and driver switch do it", "--enforce-container-sigpolicy "), ("without asking for the check", "")):
        rc, out = vm.sh(f"bootc switch --quiet {opts}{real}:latest 2>&1 | fold -w 200; exit ${{PIPESTATUS[0]}}", 120)
        check(rc != 0 and re.search("signature", out, re.I) and not deployment(vm)["staged"],
              f"An unsigned image posing as RudramOS is refused ({how})")
    # From here on the lab's registry may send anything, to get a broken update onto the PC
    vm.sh("""echo '{"default":[{"type":"insecureAcceptAnything"}]}' >/etc/containers/policy.json""")
    rc, _ = vm.sh(f"bootc switch --quiet {HOST_IP}:5000/broken:latest", 900)
    check(rc == 0, "Broken update installed")
    log(str(deployment(vm)))
    vm.sh("systemctl is-active pcos-start-ok; grub2-editenv /boot/grub2/grubenv list; cat /boot/grub2/custom.cfg")
    vm.off()

    vm = VM()
    check(not vm.up(75), "The broken update doesn't start")
    vm.shot("01-broken-start")
    vm.kill()

    # Next start: the menu waits by itself, long enough to choose
    vm = VM()
    for i in range(1, 5):  # the menu shows after about 3 s and waits 10
        time.sleep(1.5)
        vm.shot(f"02-second-start-{i}")
    vm.key("down")
    time.sleep(1)
    vm.shot("03-menu-second-entry")
    vm.key("ret")
    ok = vm.up(120)
    vm.shot("04-after-choice")
    check(ok, "After the failed start the menu waits: second entry, Enter starts the previous version")
    if not ok:
        vm.kill()
        return
    d = deployment(vm)
    check("broken" not in str(d["booted"]), f"Running the previous version {d}")
    rc, _ = vm.sh("/usr/libexec/pcos/pcos-update rollback", 200)
    check(rc == 0, "Updates > Roll back works from there")
    vm.off()
    vm = VM()
    check(vm.up(150), "Next start, touching nothing: starts the working version")
    check("broken" not in str(deployment(vm)["booted"]), "It stays on the working version")
    time.sleep(20)
    out = vm.sh("systemctl is-active graphical.target pcos-start-ok; grub2-editenv /boot/grub2/grubenv list")[1]
    check("rudramos_start=ok" in out, "A finished start is remembered: the menu is short again")
    vm.off()


# ---------------------------------------------------------------- login screen, lock screen

def login() -> None:
    vm = VM()
    time.sleep(9)
    for i in range(4):
        vm.shot(f"00-boot-{i}")
        time.sleep(2)
    check(vm.up(150), "PC starts")
    add_user(vm)
    vm.off()
    vm = VM()
    check(vm.up(150), "PC starts with a user")
    time.sleep(35)
    vm.shot("01-login")
    vm.key("ret")
    time.sleep(4)
    vm.shot("02-login-password")
    vm.type(PASSWORD + "\n")
    time.sleep(45)
    vm.shot("03-first-login")
    rc, out = vm.sh(f"loginctl list-sessions --no-legend; loginctl show-user {USER} -p State")
    check("State=active" in out, "Signing in on the real login screen works")
    vm.sh(f"install -d -o {USER} -g {USER} /var/home/{USER}/.config/x; runuser -u {USER} -- pcos-setup --help | head -5")
    vm.key("meta_l")  # out of the overview GNOME starts in
    time.sleep(3)
    vm.shot("04-desktop")
    vm.key("meta_l", "l")
    time.sleep(6)
    vm.shot("05-locked")
    out = vm.sh(f"loginctl show-session $(loginctl list-sessions --no-legend | awk '$3==\"{USER}\"&&$4!=\"-\"{{print $1; exit}}') -p LockedHint -p Type")[1]
    check("LockedHint=yes" in out, "Super+L locks")
    vm.key("spc")
    time.sleep(3)
    vm.shot("06-unlock-password")
    vm.type(PASSWORD + "\n")
    time.sleep(5)
    vm.shot("07-unlocked")
    out = vm.sh(f"loginctl show-session $(loginctl list-sessions --no-legend | awk '$3==\"{USER}\"&&$4!=\"-\"{{print $1; exit}}') -p LockedHint")[1]
    check("LockedHint=no" in out, "The password unlocks")
    rc, out = vm.sh("journalctl -b --no-pager -o cat _COMM=gnome-shell | grep -E 'JS ERROR|Failed to load background' | sort | uniq -c")
    check(not out.strip(), "No errors from GNOME Shell or the RudramOS extensions")
    vm.sh("systemctl --failed --no-legend; systemctl status --no-pager -l bootloader-update | tail -12")
    vm.sh("journalctl -b -p err --no-pager -o cat | grep -v plugdev | sort | uniq -c | sort -rn | head -20")
    vm.sh(f"runuser -u {USER} -- systemctl --user --failed --no-legend 2>&1 | head; pcos-look status 2>&1 | head -3")
    vm.off()


# ---------------------------------------------------------------- perf (cost of the hardening flags)

BENCH = r"""
import mmap, os, subprocess, tempfile, time, json
def best(f, n=7):
    r = []
    for _ in range(n):
        t = time.perf_counter(); f(); r.append(time.perf_counter() - t)
    return sorted(r)[len(r) // 2]
def cpu():
    x = 0
    for i in range(6_000_000): x += i * i
def memory():
    m = mmap.mmap(-1, 1 << 30)
    for o in range(0, 1 << 30, 4096): m[o] = 1
    m.close()
def syscalls():
    for _ in range(1_500_000): os.getppid()
def files():
    d = tempfile.mkdtemp(dir="/dev/shm")
    for i in range(20000):
        with open(f"{d}/{i}", "wb") as f: f.write(b"x" * 8000)
    for i in range(20000): os.unlink(f"{d}/{i}")
    os.rmdir(d)
def programs():
    for _ in range(300): subprocess.run(["/usr/bin/true"])
print(json.dumps({f.__name__: best(f) for f in (cpu, memory, syscalls, files, programs)}))
"""
FLAGS = ["slab_nomerge", "init_on_alloc=1", "init_on_free=1", "page_alloc.shuffle=1", "randomize_kstack_offset=on", "vsyscall=none"]


STATES = {
    "all": FLAGS,
    "no init_on_free": [f for f in FLAGS if f != "init_on_free=1"] + ["init_on_free=0"],
    "none": ["init_on_alloc=0", "init_on_free=0", "page_alloc.shuffle=0", "randomize_kstack_offset=off"],
}


def perf() -> None:
    data: dict[str, list[dict]] = {k: [] for k in STATES}
    vm = VM()
    check(vm.up(150), "PC starts")
    cmdline = vm.sh("cat /proc/cmdline")[1]
    check(all(f in cmdline.split() for f in FLAGS), "The hardening flags are active on an installed PC")
    vm.sh("systemctl set-default multi-user.target; systemctl mask uupd.timer brew-preinstall")
    order = ["all", "no init_on_free", "none"] * 3
    every = sorted({f for s in STATES.values() for f in s})
    for i, state in enumerate(order):
        time.sleep(10)
        c = vm.sh("cat /proc/cmdline", quiet=True)[1].split()
        check(all(f in c for f in STATES[state]), f"round {i // 3 + 1}: started with {state}")
        vm.sh("mkdir -p /run/b; cat >/run/b/bench.py", stdin=BENCH, quiet=True)
        out = vm.sh("python3 /run/b/bench.py", 170, quiet=True)[1]
        data[state].append(json.loads(out.strip().splitlines()[-1]))
        log(f"{state}: " + ", ".join(f"{k} {v:.3f}" for k, v in data[state][-1].items()))
        if i + 1 < len(order):
            vm.sh("rpm-ostree kargs " + " ".join([f"--delete-if-present={f}" for f in every]
                                                 + [f"--append={f}" for f in STATES[order[i + 1]]]), 170, quiet=True)
        vm.off()
        if i + 1 < len(order):
            vm = VM()
            vm.up(150)
    log("median seconds (cost compared with no flags):")
    for k in data["all"][0]:
        base = statistics.median(d[k] for d in data["none"])
        log(f"  {k:9}" + "".join(f" | {s}: {statistics.median(d[k] for d in v):.3f} ({100 * (statistics.median(d[k] for d in v) / base - 1):+.1f} %) "
                                 f"{[round(d[k], 2) for d in v]}" for s, v in data.items()))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    network_up()
    name = sys.argv[1]
    try:
        {"selftest": selftest, "scan": scan, "tpm": tpm, "admin": admin, "update": update, "login": login, "perf": perf}[name]()
    except Exception as e:  # noqa: BLE001  report what was found so far
        import traceback
        traceback.print_exc()
        check(False, f"drill stopped: {e!r}")
    print(f"\n==== {name}: {sum(ok for ok, _ in results)} of {len(results)} passed")
    for ok, text in results:
        print(("PASS  " if ok else "FAIL  ") + text)
    subprocess.run("pkill qemu-system; pkill swtpm; true", shell=True)
    sys.exit(0 if results and all(ok for ok, _ in results) else 1)
