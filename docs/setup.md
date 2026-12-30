# Build and setup

Use only a JMR540 you own and a trusted, compatible system image. Before writing anything, verify your partition layout against the constants in `build.sh` and establish a way to restore stock firmware. Fastboot fetch did not work on the prototype. A failed flash can prevent boot.

## Build privately

Use a disposable x86-64 Alpine Linux VM. Install Python, UBI Reader, mtd-utils-ubi, OpenSSH key generation tools, Dropbear, patchelf, and qemu-arm. Put `ubireader_extract_files` on PATH. Obtain the ARMv7 packages for Dropbear, musl and zlib, including their dependencies, using the official Alpine repositories and signing keys. Extract them into `/tmp/arm`. Disconnect the VM from the network before extracting the firmware. Keep all inputs and build outputs outside Git.

Generate a dedicated Ed25519 key on your computer with `ssh-keygen -t ed25519`. Transfer only its public key to the VM. As root in the VM, run:

```sh
sh build.sh /private/system.img /private/client.pub /private/new-output
cd /private/new-output
sha256sum -c SHA256SUMS
```

Review the resulting filesystem and boot scripts. The recipe assumes the stock USB bridge at 192.168.225.1 and the vendor SysV startup layout. The generated image contains a private host key. Save the separate host public key for pinning your SSH connection.

On the reference unit, holding the recessed reset button while attaching the USB cable entered Fastboot. Verify the selected device with `fastboot devices`, `fastboot getvar product` and `fastboot getvar version-bootloader`. The reference reported JioFi3 and V045. After verifying compatibility and recovery, use `fastboot -s YOUR_SERIAL flash system /private/new-output/ssh-system.img`, then `fastboot -s YOUR_SERIAL reboot`.

## Configure over USB

Create a private known_hosts file containing the line `192.168.225.1 ssh-ed25519 BASE64_KEY` using the two fields from the generated `host.pub`. Verify root SSH with your dedicated key and pinned host file. Load a passphrase-protected client key into your SSH agent before running the helper.

```sh
python gateway.py --key /private/client --hosts /private/known_hosts wifi
python gateway.py --key /private/client --hosts /private/known_hosts status
```

Use a network you control with WPA2-PSK/CCMP and DHCP. Confirm a default route via wlan0. Insert a writable microSD card at /media/card and download the Linux ARM binary and matching SHA-256 digest from the [official cloudflared releases](https://github.com/cloudflare/cloudflared/releases).

Create a remotely managed tunnel in Cloudflare One. Enter its token at the masked prompt:

```sh
python gateway.py --key /private/client --hosts /private/known_hosts tunnel /private/cloudflared-linux-arm RELEASE_SHA256
```

Add the [private CIDR route](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/private-net/cloudflared/connect-cidr/) for your authorized LAN services. Restrict device enrollment and Gateway access policies. Use a matching Cloudflare One profile with Split Tunnels Include for the same ranges. Enroll a client, disconnect it from home Wi-Fi, and open an allowed service by private address and port. Repeat after a complete power cut on your intended adapter.

## Troubleshooting

- No USB SSH: check the USB data cable, DHCP lease, pinned host key, and board compatibility.
- Scanning: check WPA2 compatibility and `/var/log/jmr-wpa.log` locally. The service uses a driver scan and explicit BSS selection.
- No tunnel: check Wi-Fi, DHCP, DNS, microSD, the connector checksum, outbound port 7844, and UTC. The hardware clock can reset to 1980. Startup retries time synchronization.
- Healthy tunnel but timeout: check the client profile's split-tunnel ranges and Gateway policies, then verify the target service directly from the LAN.
- Keep original firmware and generated credentials in a private backup. Restore using your verified recovery procedure if a boot fails.
