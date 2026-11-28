"""Exercise native scan completion without starting Bluetooth inquiry."""
import importlib.util
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location(
    'discovery', Path(__file__).resolve().parents[1] / 'scripts/lib/magic-repair/discovery.py')
discovery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(discovery)


class AppleObject:
    def __init_subclass__(cls, protocols):
        super().__init_subclass__()

    @classmethod
    def alloc(cls):
        return cls()

    def init(self):
        return self


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.inquiry = Mock()
        self.inquiry.start.return_value = 0
        self.inquiry.foundDevices.return_value = []
        self.create_inquiry = Mock(return_value=self.inquiry)
        self.completion = (0, False)
        modules = dict(
            Foundation=SimpleNamespace(NSObject=AppleObject),
            IOBluetooth=SimpleNamespace(
                IOBluetoothDeviceInquiry=SimpleNamespace(inquiryWithDelegate_=self.create_inquiry)),
            CoreFoundation=SimpleNamespace(
                CFRunLoopRunInMode=self.deliver_completion, kCFRunLoopDefaultMode=object()),
            objc=SimpleNamespace(protocolNamed=lambda name: name),
        )
        module_patch = patch.dict(sys.modules, modules)
        module_patch.start()
        self.addCleanup(module_patch.stop)

    def deliver_completion(self, *_):
        delegate = self.create_inquiry.call_args.args[0]
        delegate.deviceInquiryComplete_error_aborted_(self.inquiry, *self.completion)

    def test_successful_empty_scan(self):
        self.assertEqual(discovery.scan(), [])
        self.inquiry.setInquiryLength_.assert_called_once_with(10)
        self.inquiry.setUpdateNewDeviceNames_.assert_called_once_with(True)
        self.inquiry.start.assert_called_once()

    def test_successful_scan_uses_names_and_addresses(self):
        device = Mock()
        device.addressString.return_value = 'aa-bb-cc-dd-ee-ff'
        device.name.return_value = None
        self.inquiry.foundDevices.return_value = [device]
        self.assertEqual(discovery.scan(), [{'address': 'aa-bb-cc-dd-ee-ff', 'name': None}])

    def test_start_failure_never_publishes_results(self):
        self.inquiry.start.return_value = -536870187
        with self.assertRaisesRegex(RuntimeError, 'failed to start'):
            discovery.scan()
        self.inquiry.foundDevices.assert_not_called()

    def test_error_or_aborted_callback_never_publishes_partial_results(self):
        for completion in ((-536870187, False), (0, True)):
            with self.subTest(completion=completion):
                self.completion = completion
                with self.assertRaisesRegex(RuntimeError, 'inquiry failed'):
                    discovery.scan()
        self.inquiry.foundDevices.assert_not_called()
