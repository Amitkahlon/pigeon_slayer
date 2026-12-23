#!/usr/bin/env python3
"""Print the bird detector's messages: a stand-in for the C control app.

    ./vision_listener.py [--path /tmp/pigeon_vision.sock]

It binds the socket (like the C app will), so start it before or after
bird_detector.py, in a second terminal.
"""
import argparse
import os
import socket

from vision_protocol import SOCKET_PATH, parse_message


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--path", default=SOCKET_PATH)
    args = ap.parse_args()
    if os.path.exists(args.path):
        os.unlink(args.path)               # stale socket from an earlier run
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    sock.bind(args.path)
    print("listening on %s (Ctrl+C to stop)" % args.path)
    try:
        while True:
            data = sock.recv(4096)
            try:
                seq, t_ms, w, h, dets = parse_message(data)
            except ValueError as e:
                print("BAD MESSAGE:", e)
                continue
            print(data.decode().rstrip())
    except KeyboardInterrupt:
        pass
    finally:
        sock.close()
        os.unlink(args.path)


if __name__ == "__main__":
    main()
