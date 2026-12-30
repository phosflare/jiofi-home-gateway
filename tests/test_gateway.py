import unittest
from unittest.mock import patch

import gateway


class GatewayTests(unittest.TestCase):
    def test_wpa_reference_vector(self):
        config = gateway.wifi_config("IEEE", "password")
        self.assertIn("ssid=49454545", config)
        self.assertIn(
            "psk=f42c6fc52df0ebef9ebb4b90b38a5f902e83fe1b135a70e23aed762e9710a12e",
            config,
        )
        self.assertNotIn("password", config)

    def test_wifi_rejects_short_passphrase(self):
        with self.assertRaises(ValueError):
            gateway.wifi_config("test", "short")

    def test_unsafe_upload_rejected(self):
        with self.assertRaises(ValueError):
            gateway.upload("/etc/../file", "data")

    def test_wifi_passphrase_stays_out_of_command(self):
        with patch("gateway.apply") as apply, patch("builtins.input", return_value="IEEE"):
            with patch("gateway.getpass.getpass", return_value="password"):
                gateway.configure_wifi([])
        self.assertNotIn("password", apply.call_args.args[1])
