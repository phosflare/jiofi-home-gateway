"""Configure a privately built JMR540 over pinned USB SSH."""
import argparse
import getpass
import hashlib
import ipaddress
import os
from pathlib import Path
import re
import subprocess
import sys
import warnings

DEVICE = Path(__file__).resolve().parent / "device"
USB = "192.168.225.1"


def wifi_config(ssid, password):
    name = ssid.encode("utf-8")
    if not 1 <= len(name) <= 32 or not ssid.isascii() or not ssid.isprintable():
        raise ValueError("Use a printable ASCII SSID of 1 to 32 bytes.")
    if not 8 <= len(password) <= 63 or not password.isascii() or not password.isprintable():
        raise ValueError("Use an 8 to 63 character printable ASCII WPA2 passphrase.")
    key = hashlib.pbkdf2_hmac("sha1", password.encode(), name, 4096, 32)
    return ("ctrl_interface=/var/run/jmr-wpa\nnetwork={\n"
            f" ssid={name.hex()}\n psk={key.hex()}\n"
            " key_mgmt=WPA-PSK\n proto=RSN\n pairwise=CCMP\n}\n")


def upload(path, body):
    if not re.fullmatch(r"/[a-zA-Z0-9/._-]+", path) or ".." in path:
        raise ValueError("Invalid target")
    if "JMR_END" in body:
        raise ValueError("Invalid input delimiter")
    return f"cat > {path}.new <<'JMR_END'\n{body.rstrip()}\nJMR_END\nmv {path}.new {path}\n"


def install_service(name):
    return upload("/etc/init.d/" + name, (DEVICE / name).read_text()) + (
        f"chmod 700 /etc/init.d/{name}\nsh -n /etc/init.d/{name}\n"
    )


def enable(service, order):
    return (f'for level in 2 3 4 5; do ln -sf ../init.d/{service} '
            f'"/etc/rc$level.d/S{order}{service}"; done\n')


def send(ssh, command, data=b""):
    result = subprocess.run([*ssh, command], input=data, timeout=180)
    if result.returncode:
        raise RuntimeError(f"Remote command failed (exit {result.returncode}).")


def apply(ssh, script):
    preamble = """set -eu
umask 077
mount -o remount,rw /
trap 'sync; mount -o remount,ro / || echo "Check root mount state" >&2' EXIT
"""
    send(ssh, "/bin/sh", (preamble + script + "\n").encode())


def configure_wifi(ssh):
    config = wifi_config(input("Home SSID: "), getpass.getpass("WPA2 passphrase: "))
    script = install_service("jmr-wifi")
    script += upload("/etc/jmr-wifi-dhcp", (DEVICE / "jmr-wifi-dhcp").read_text())
    script += "chmod 700 /etc/jmr-wifi-dhcp\n"
    script += upload("/etc/jmr-wifi.conf", config)
    script += """/etc/init.d/jmr-wifi stop
/etc/init.d/jmr-wifi connect
ip route show default dev wlan0 | grep '^default'
for level in 2 3 4 5; do rm -f "/etc/rc$level.d/S99jmr-usb-only"; done
"""
    apply(ssh, script + enable("jmr-wifi", 99))


def configure_tunnel(ssh, binary, digest):
    content = binary.read_bytes()
    if hashlib.sha256(content).hexdigest() != digest.lower():
        raise ValueError("Check the Linux ARM release digest.")
    token = getpass.getpass("Tunnel token only: ").strip()
    if not re.fullmatch(r"eyJ[A-Za-z0-9+/=_-]{60,}", token):
        raise ValueError("Expected a remotely managed tunnel token.")
    directory = "/media/card/jmr-cloudflare"
    send(ssh, f"set -eu; grep -q ' /media/card ' /proc/mounts; "
              f"mkdir -p {directory}; cat > {directory}/cloudflared.new", content)
    script = f"""cd {directory}
printf '%s  %s\\n' '{digest.lower()}' cloudflared.new | sha256sum -c
chmod 755 cloudflared.new
./cloudflared.new --version
if [ -x /etc/init.d/jmr-cloudflared ]; then /etc/init.d/jmr-cloudflared stop; sleep 3; fi
mv cloudflared.new cloudflared
"""
    script += upload("/etc/jmr-cloudflare.token", token)
    script += upload("/etc/jmr-cloudflare.sha256", digest.lower())
    script += install_service("jmr-cloudflared") + enable("jmr-cloudflared", 98)
    apply(ssh, script + "/etc/init.d/jmr-cloudflared start\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--hosts", type=Path, required=True)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("wifi")
    commands.add_parser("status")
    tunnel = commands.add_parser("tunnel")
    tunnel.add_argument("binary", type=Path)
    tunnel.add_argument("sha256")
    args = parser.parse_args()
    warnings.simplefilter("error", getpass.GetPassWarning)
    ssh = ["ssh", "-i", str(args.key.resolve(strict=True)), "-o", "BatchMode=yes",
           "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=yes",
           "-o", f"UserKnownHostsFile={args.hosts.resolve(strict=True)}",
           "-o", "ConnectTimeout=8", "root@" + str(ipaddress.ip_address(USB))]
    if args.action == "wifi":
        configure_wifi(ssh)
    elif args.action == "tunnel":
        configure_tunnel(ssh, args.binary, args.sha256)
    else:
        send(ssh, "date -u; ip -4 addr show wlan0; ip route show default dev wlan0; "
                  "df -h / /media/card; grep -c 'Registered tunnel connection' "
                  "/var/log/jmr-cloudflared.log || :")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired, getpass.GetPassWarning) as exc:
        sys.exit(str(exc))
