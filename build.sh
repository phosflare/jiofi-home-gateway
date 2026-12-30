#!/bin/sh
# Only run as root in a disposable offline Linux VM with trusted inputs.
set -eu
umask 077
source_dir=$(cd "$(dirname "$0")" && pwd)
test "$#" -eq 3 || { echo 'Usage: build.sh SYSTEM.img CLIENT.pub NEW_OUTPUT_DIRECTORY' >&2; exit 2; }
test "$(id -u)" = 0
test -d /tmp/arm
test ! -e /opt/jmr-ssh
test ! -L /opt/jmr-ssh
test ! -e /tmp/recheck
public_key=$(realpath "$2")
test "$(wc -l < "$public_key")" -eq 1
grep -Eq '^ssh-ed25519 [A-Za-z0-9+/=]+( |$)' "$public_key"
test "$(wc -c < "$1")" -eq 53477376
mkdir -m 700 "$3"
out=$(realpath "$3")
image=$(realpath "$1")
cd "$out"
ubireader_extract_files -k -o roots "$image"
set -- roots/*/rootfs
test "$#" -eq 1
root="$out/$1"
test -f "$root/etc/init.d/thttpd.sh"
test -f "$root/etc/init.d/fx_ap"
test -x "$root/usr/sbin/wpa_supplicant"
test ! -e "$root/etc/jmr-wifi.conf"
test ! -e "$root/etc/jmr-cloudflare.token"
# Do not ship the stock web interface. Keep the original files in the private input.
for level in 2 3 4 5; do
  rm -f "$root/etc/rc$level.d/S20thttpd.sh"
done
test ! -L "$root/usr"
test -d "$root/usr/www"
rm -rf "$root/usr/www"

base="$root/opt/jmr-ssh"
test ! -e "$base"
install -d -m 755 "$base"
binary="$(find /tmp/arm -type f -name dropbear | head -n 1)"
interpreter="$(find /tmp/arm -type f -name 'ld-musl-arm*.so.1' | head -n 1)"
if test -z "$interpreter"; then
  interpreter="$(find /tmp/arm -type f -name 'libc.musl-arm*.so.1' | head -n 1)"
fi
if test -z "$interpreter"; then interpreter="$(find /tmp/arm -type f -name libc.so | head -n 1)"; fi
zlib="$(find /tmp/arm -type f -name 'libz.so.1.*' | head -n 1)"
test -n "$binary" && test -n "$interpreter" && test -n "$zlib"
install -m 755 "$binary" "$base/dropbear"
install -m 755 "$interpreter" "$base/ld-musl.so.1"
install -m 644 "$zlib" "$base/libz.so.1"
ln -s ld-musl.so.1 "$base/libc.musl-armv7.so.1"
for library in /tmp/arm/lib/libutmps.so* /tmp/arm/usr/lib/libutmps.so* /tmp/arm/lib/libskarnet.so* /tmp/arm/usr/lib/libskarnet.so*; do
  if test -f "$library"; then cp -L "$library" "$base/"; fi
done
patchelf --print-needed "$base/dropbear"
patchelf --set-interpreter /opt/jmr-ssh/ld-musl.so.1 --force-rpath --set-rpath /opt/jmr-ssh "$base/dropbear"
mkdir -p /opt
ln -s "$base" /opt/jmr-ssh
qemu-arm -E LD_LIBRARY_PATH=/opt/jmr-ssh "$base/dropbear" -V
dropbearkey -t ed25519 -f "$base/host-key"
chmod 600 "$base/host-key"
dropbearkey -y -f "$base/host-key" | grep '^ssh-ed25519 ' > host.pub
homedir=$(awk -F: '$1=="root" {print $6}' "$root/etc/passwd")
test "$homedir" = /home/root
install -d -m 700 "$root$homedir/.ssh"
install -m 600 "$public_key" "$root$homedir/.ssh/authorized_keys"
chmod 600 "$root$homedir/.ssh/authorized_keys"
cat > "$root/etc/init.d/jmr-ssh" <<'INIT'
#!/bin/sh
USB_IP=192.168.225.1
USB_BRIDGE=bridge0
base=/opt/jmr-ssh
pidfile=/var/run/jmr-ssh.pid
case "$1" in
  start)
    (
      retries=30
      until ip addr show "$USB_BRIDGE" 2>/dev/null | grep -Fq "$USB_IP/"; do
        retries=$((retries - 1))
        [ "$retries" -gt 0 ] || exit 1
        sleep 2
      done
      iptables -I INPUT 1 -i "$USB_BRIDGE" -d "$USB_IP" -p tcp --dport 22 -j ACCEPT || exit 1
      export LD_LIBRARY_PATH="$base"
      exec "$base/dropbear" -s -j -k -p "$USB_IP:22" -r "$base/host-key" -P "$pidfile"
    ) &
    ;;
  stop)
    if [ -f "$pidfile" ]; then kill "$(cat "$pidfile")"; fi
    iptables -D INPUT -i "$USB_BRIDGE" -d "$USB_IP" -p tcp --dport 22 -j ACCEPT 2>/dev/null || :
    ;;
  *) exit 1 ;;
esac
INIT
chmod 755 "$root/etc/init.d/jmr-ssh"
sh -n "$root/etc/init.d/jmr-ssh"
for level in 2 3 4 5; do
  test -d "$root/etc/rc$level.d"
  ln -s ../init.d/jmr-ssh "$root/etc/rc$level.d/S99jmr-ssh"
done
install -m 755 "$source_dir/device/jmr-usb-only" "$root/etc/init.d/jmr-usb-only"
for level in 2 3 4 5; do
  ln -s ../init.d/jmr-usb-only "$root/etc/rc$level.d/S99jmr-usb-only"
done
mkfs.ubifs -x lzo -f 8 -k r5 -e 126976 -l 5 -j 8388608 -c 1073 -m 2048 -p 1 -r "$root" -o rootfs.ubifs
printf '%s\n' '[rootfs]' 'mode=ubi' 'image=rootfs.ubifs' 'vol_type=dynamic' 'vol_id=0' 'vol_name=rootfs' 'vol_alignment=1' 'vol_size=42029056' > ubi.ini
ubinize -p 131072 -m 2048 -s 2048 -O 2048 -Q 33571936 -o ssh-system.img ubi.ini
test "$(wc -c < ssh-system.img)" -le 53477376
ubireader_extract_files -k -o "$out/recheck" ssh-system.img
set -- "$out/recheck"/*/rootfs
test "$#" -eq 1
cmp "$root/etc/init.d/jmr-ssh" "$1/etc/init.d/jmr-ssh"
cmp "$root/opt/jmr-ssh/dropbear" "$1/opt/jmr-ssh/dropbear"
cmp "$root/home/root/.ssh/authorized_keys" "$1/home/root/.ssh/authorized_keys"


sha256sum ssh-system.img > SHA256SUMS
echo 'Keep this image private. Compare host.pub with the device before connecting.'
