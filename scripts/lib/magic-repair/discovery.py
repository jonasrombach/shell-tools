"""Perform one Classic inquiry and publish only a successfully completed scan."""
import json
import sys


def scan():
    from CoreFoundation import CFRunLoopRunInMode, kCFRunLoopDefaultMode
    from Foundation import NSObject
    from IOBluetooth import IOBluetoothDeviceInquiry
    from objc import protocolNamed

    class InquiryDelegate(NSObject, protocols=[protocolNamed('IOBluetoothDeviceInquiryDelegate')]):
        completion = None

        def deviceInquiryComplete_error_aborted_(self, inquiry, error, aborted):
            self.completion = error, aborted

    delegate = InquiryDelegate.alloc().init()
    inquiry = IOBluetoothDeviceInquiry.inquiryWithDelegate_(delegate)
    if inquiry is None:
        raise RuntimeError('Cannot create Bluetooth inquiry.')
    inquiry.setInquiryLength_(10)
    inquiry.setUpdateNewDeviceNames_(True)
    error = inquiry.start()
    if error:
        raise RuntimeError(f'Bluetooth inquiry failed to start (0x{error & 0xffffffff:08x}).')
    # The caller enforces the deadline even if the framework stops responding.
    while delegate.completion is None:
        CFRunLoopRunInMode(kCFRunLoopDefaultMode, 0.25, False)
    error, aborted = delegate.completion
    if error or aborted:
        raise RuntimeError(f'Bluetooth inquiry failed (0x{error & 0xffffffff:08x}, aborted={bool(aborted)}).')
    return [{'address': device.addressString(), 'name': device.name()}
            for device in inquiry.foundDevices()]


if __name__ == '__main__':
    try:
        print(json.dumps(scan()))
    except (ImportError, AttributeError) as error:
        print(f'Bluetooth discovery unavailable: {error}. Rerun ./install.sh.', file=sys.stderr)
        sys.exit(1)
    except RuntimeError as error:
        print(error, file=sys.stderr)
        sys.exit(1)
