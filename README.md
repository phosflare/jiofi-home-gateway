# JioFi Home Gateway

Repurpose a JioFi JMR540 as a Wi-Fi client and use Cloudflare Tunnel to reach your home network from a phone or laptop. The gateway runs independently of the setup computer. No SIM is needed.

The prototype was tested on JMR540 V045 hardware with R6.16 firmware. It reconnected on external USB power with the battery removed, and a phone on mobile data reached the home router. The public scripts are an adaptation of that setup. A fresh build from this repository has not been flashed or tested end to end. Other models and revisions are unverified.

## Get started

1. Read the [build and setup guide](docs/setup.md). Start with a spare unit, a verified recovery path, and a trusted microSD card.
2. Set up USB SSH with your own key, join your WPA2 Wi-Fi, and install the official ARM Cloudflare connector.
3. Enroll your phone or laptop in Cloudflare One and test from outside your home Wi-Fi.

Open a [question or bug report](https://github.com/phosflare/jiofi-home-gateway/issues/new/choose) or submit a pull request. See [Contributing](CONTRIBUTING.md) and [Security](SECURITY.md).

The original project code is [MIT-licensed](LICENSE). This independent project requires separately obtained vendor firmware and third-party software. Keep generated images, firmware dumps, keys, passwords and tunnel tokens private.
