"""Check whether macOS registered the selected Bluetooth address for input."""
import plistlib
import subprocess
import sys
import time


def registered(devices, address):
    for device in devices:
        transport = device.get('Transport', '')
        if device.get('BluetoothDevice') is not True and not str(transport).startswith('Bluetooth'):
            continue
        for key in ('DeviceAddress', 'PhysicalDeviceUniqueID', 'SerialNumber'):
            value = device.get(key)
            if isinstance(value, str) and value.lower().replace('-', ':') == address:
                return True
    return False


def wait_for_input(address):
    deadline = time.monotonic() + 1
    while True:
        data = subprocess.check_output(['/usr/sbin/ioreg', '-a', '-r', '-d', '1', '-c', 'IOHIDEventService'])
        if registered(plistlib.loads(data), address):
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.2)


if __name__ == '__main__':
    try:
        print('ready' if wait_for_input(sys.argv[1]) else 'missing')
    except (OSError, ValueError, plistlib.InvalidFileException, subprocess.SubprocessError):
        sys.exit('Could not read macOS input devices.')
