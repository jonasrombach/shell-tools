"""Bound subprocesses and replace the remembered device file."""
import os
import signal
import stat
import subprocess
import sys
import time

GRACE = 0.2


def signal_group(pid, signum):
    try:
        os.killpg(pid, signum)
    except ProcessLookupError:
        pass


def supervise(limit_ms, end_ms, capture, marker, label, command):
    interrupted = 0

    def interrupt(signum, _frame):
        nonlocal interrupted
        interrupted = signum

    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, interrupt)

    started = time.monotonic()
    deadline = started + limit_ms / 1000
    if end_ms:
        deadline = min(deadline, end_ms / 1000)
    if started >= deadline:
        with open(marker, 'w', encoding='ascii'):
            pass
        return 75
    next_update = started + 5
    relay_command = ['/bin/cat'] if capture == '-' else ['/usr/bin/tee', capture]
    stdin = None if label == 'pairing' else subprocess.DEVNULL
    with subprocess.Popen(command, stdin=stdin, stderr=subprocess.PIPE, start_new_session=True) as child:
        try:
            with subprocess.Popen(relay_command, stdin=child.stderr, stdout=2,
                                  start_new_session=True) as relay:
                child.stderr.close()
                while child.poll() is None and not interrupted:
                    now = time.monotonic()
                    if now >= deadline:
                        break
                    if now >= next_update:
                        print(f'  [wait] Still {label}: {now - started:.0f}s elapsed.',
                              file=sys.stderr, flush=True)
                        next_update += 5
                    try:
                        child.wait(timeout=min(0.1, deadline - now))
                    except subprocess.TimeoutExpired:
                        pass

                status = child.poll()
                if status is None:
                    signal_group(child.pid, signal.SIGTERM)
                    try:
                        child.wait(timeout=GRACE)
                    except subprocess.TimeoutExpired:
                        pass
                # Descendants may outlive the command and hold the relay pipe open.
                signal_group(child.pid, signal.SIGKILL)
                try:
                    relay.wait(timeout=GRACE)
                except subprocess.TimeoutExpired:
                    signal_group(relay.pid, signal.SIGKILL)
                if interrupted:
                    return 128 + interrupted
                if status is None:
                    with open(marker, 'w', encoding='ascii'):
                        pass
                    return 75
                return status if status >= 0 else 128 - status
        finally:
            if child.poll() is None:
                signal_group(child.pid, signal.SIGKILL)


def replace(source, target):
    try:
        mode = os.lstat(target).st_mode
    except FileNotFoundError:
        pass
    else:
        if not stat.S_ISREG(mode):
            raise ValueError(f'Not a regular file: {target}')
    os.replace(source, target)


if __name__ == '__main__':
    action, *args = sys.argv[1:]
    try:
        if action == 'clock':
            print(time.monotonic_ns() // 1_000_000)
        elif action == 'replace':
            replace(*args)
        elif action == 'run':
            limit, end, capture_path, timeout_marker, label, *command = args
            sys.exit(supervise(int(limit), int(end), capture_path, timeout_marker, label, command))
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        sys.exit(71)
