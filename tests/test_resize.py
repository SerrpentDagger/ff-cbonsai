#!/usr/bin/env python3
"""Verify an interactive redraw uses the terminal's new dimensions."""

import fcntl
import os
import pty
import select
import signal
import struct
import sys
import termios
import time


def set_size(fd, rows, columns):
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))


def read_until(fd, expected, timeout):
    output = bytearray()
    deadline = time.monotonic() + timeout
    while expected not in output and time.monotonic() < deadline:
        ready, _, _ = select.select([fd], [], [], deadline - time.monotonic())
        if ready:
            try:
                output.extend(os.read(fd, 65536))
            except OSError:
                break
    return expected in output


def main():
    binary = os.path.abspath(sys.argv[1])
    child, terminal = pty.fork()
    if child == 0:
        os.environ["TERM"] = "xterm-256color"
        os.execv(binary, [binary, "--seed", "1"])

    try:
        set_size(terminal, 24, 80)
        time.sleep(0.3)
        for rows, columns in ((40, 100), (32, 70), (45, 120), (24, 80)):
            set_size(terminal, rows, columns)
            # The base should remain centered on the last four rows after each
            # SIGWINCH, including after shrinking and growing repeatedly.
            base_row = rows - 3
            base_column = columns // 2 - 15 + 1
            position = bytes([27]) + f"[{base_row};{base_column}H".encode()
            if not read_until(terminal, position, 3):
                raise AssertionError(
                    f"redraw did not reposition the base at {rows}x{columns}"
                )
        os.write(terminal, b"q")
        os.waitpid(child, 0)
        print("ok: redraw uses resized terminal dimensions")
    finally:
        try:
            os.kill(child, signal.SIGKILL)
        except ProcessLookupError:
            pass
        os.close(terminal)


if __name__ == "__main__":
    main()
