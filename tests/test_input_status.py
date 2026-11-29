"""Check input-service matching without reading the host registry."""
import importlib.util
from pathlib import Path
import unittest


spec = importlib.util.spec_from_file_location(
    'input_status', Path(__file__).resolve().parents[1] / 'scripts/lib/magic-repair/input_status.py')
input_status = importlib.util.module_from_spec(spec)
spec.loader.exec_module(input_status)


class InputStatusTests(unittest.TestCase):
    def test_matches_bluetooth_input_service_by_device_address(self):
        self.assertTrue(input_status.registered([
            {'BluetoothDevice': True, 'DeviceAddress': 'AA-BB-CC-DD-EE-FF'},
        ], 'aa:bb:cc:dd:ee:ff'))

    def test_identical_product_or_non_bluetooth_device_cannot_match(self):
        self.assertFalse(input_status.registered([
            {'Product': 'Magic Trackpad', 'Transport': 'Bluetooth', 'DeviceAddress': 'aa:bb:cc:dd:ee:ff'},
            {'Product': 'Magic Trackpad', 'Transport': 'USB', 'SerialNumber': 'aa:bb:cc:dd:ee:01'},
        ], 'aa:bb:cc:dd:ee:01'))
