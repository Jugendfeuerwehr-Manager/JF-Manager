"""Drives an interactive command in a pseudo terminal (standard library only).

usage: pty_keys.py ROWSxCOLS COMMAND [EXPECTED_TEXT KEYS]…
Waits for each text in the new output, then sends the keys. Prints everything
the command wrote and returns its exit status (124 = text did not appear).
KEYS understands \\r, \\e and similar escapes.
"""

import fcntl
import os
import pty
import select
import struct
import sys
import termios
import time


def main():
    rows, cols = map(int, sys.argv[1].split("x"))
    command, steps = sys.argv[2], sys.argv[3:]
    pid, fd = pty.fork()
    if pid == 0:
        fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        os.execvp(command, [command])

    output, position = b"", 0

    def read(timeout):
        nonlocal output
        if not select.select([fd], [], [], timeout)[0]:
            return True
        try:
            data = os.read(fd, 65536)
        except OSError:  # Linux reports the closed terminal as an error
            return False
        output += data
        return bool(data)

    failed = None
    for text, keys in zip(steps[::2], steps[1::2], strict=True):
        deadline = time.time() + 20
        while (found := output.find(text.encode(), position)) < 0:
            if time.time() > deadline or not read(0.2):
                failed = text
                break
        if failed:
            break
        position = found + len(text.encode())
        while select.select([fd], [], [], 0.15)[0] and read(0):  # let the screen settle
            pass
        os.write(fd, keys.replace("\\e", "\x1b").replace("\\r", "\r").replace("\\x03", "\x03").encode())

    if failed:
        os.kill(pid, 9)
    deadline = time.time() + 20
    while read(0.5):
        if time.time() > deadline:
            failed = "end of the command"
            os.kill(pid, 9)
            break
    status = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
    sys.stdout.buffer.write(output)
    if failed:
        print(f"\nText did not appear: {failed}")
        status = 124
    sys.exit(status if status >= 0 else 128 - status)


main()
