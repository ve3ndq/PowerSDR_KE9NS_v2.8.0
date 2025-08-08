#!/usr/bin/env python3
"""
Minimal UDP Spectrum Client for PowerSDR KE9NS v2.8.0

Listens for spectrum frames from the PowerSDR UDP Spectrum Publisher after
sending a HELLO registration datagram. Prints a compact per-frame summary and
the strongest-bin frequency.

Tested on Linux with Python 3.8+.
"""

import argparse
import socket
import struct
import sys
import time
from typing import Optional, Tuple, Dict, Any


MAGIC = b"PSDR"


def parse_frame(data: bytes) -> Optional[Dict[str, Any]]:
    off = 0
    if len(data) < 4 or data[:4] != MAGIC:
        return None
    off += 4
    if len(data) < off + 1:
        return None
    ver = data[off]
    off += 1
    if ver != 1:
        return None
    if len(data) < off + 1:
        return None
    rx = data[off]
    off += 1

    if len(data) < off + 8 + 4 + 4 + 4 + 8 + 4:
        return None
    center_hz, = struct.unpack_from('<q', data, off)
    off += 8
    low_hz, = struct.unpack_from('<i', data, off)
    off += 4
    high_hz, = struct.unpack_from('<i', data, off)
    off += 4
    samplerate, = struct.unpack_from('<i', data, off)
    off += 4
    ts_ms, = struct.unpack_from('<q', data, off)
    off += 8
    n, = struct.unpack_from('<i', data, off)
    off += 4

    expected = off + (4 * n)
    if n <= 0 or len(data) < expected:
        return None

    bins = struct.unpack_from('<' + ('f' * n), data, off)

    return {
        'ver': ver,
        'rx': rx,
        'center_hz': center_hz,
        'low_hz': low_hz,
        'high_hz': high_hz,
        'samplerate': samplerate,
        'timestamp_ms': ts_ms,
        'bin_count': n,
        'bins': bins,
    }


def strongest_bin_info(frame: Dict[str, Any]) -> Tuple[int, float, float]:
    """Return (index, dBm, freq_hz) of the strongest bin."""
    bins = frame['bins']
    if not bins:
        return -1, float('nan'), float('nan')
    idx = max(range(len(bins)), key=lambda i: bins[i])
    dbm = bins[idx]
    n = frame['bin_count']
    span_low = frame['low_hz']
    span_high = frame['high_hz']
    # Bin spacing (protect divide-by-zero):
    hz_per_bin = (span_high - span_low) / (n - 1) if n > 1 else 0.0
    # Frequency of the bin relative to center
    rel_hz = span_low + idx * hz_per_bin
    freq_hz = frame['center_hz'] + rel_hz
    return idx, dbm, freq_hz


def main() -> int:
    ap = argparse.ArgumentParser(description="UDP Spectrum Client for PowerSDR")
    ap.add_argument('--server', required=True, help='PowerSDR host/IP')
    ap.add_argument('--port', type=int, default=49490, help='UDP port (default: 49490)')
    ap.add_argument('--hello', default='PSDR-HELLO', help='HELLO prefix text (default: PSDR-HELLO)')
    ap.add_argument('--heartbeat', type=float, default=10.0, help='Seconds between HELLO heartbeats (default: 10)')
    ap.add_argument('--frames', type=int, default=0, help='Stop after N frames (0 = run forever)')
    ap.add_argument('--print-bins', action='store_true', help='Print all dBm bins (verbose)')
    args = ap.parse_args()

    server = (args.server, args.port)

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(5.0)

    hello_bytes = args.hello.encode('utf-8', errors='ignore')
    last_hello = 0.0

    def send_hello():
        nonlocal last_hello
        try:
            sock.sendto(hello_bytes, server)
            last_hello = time.time()
        except Exception as e:
            print(f"HELLO send failed: {e}", file=sys.stderr)

    send_hello()

    received = 0
    try:
        while True:
            now = time.time()
            if now - last_hello >= args.heartbeat:
                send_hello()

            try:
                data, _ = sock.recvfrom(65535)
            except socket.timeout:
                # Keep our registration alive
                send_hello()
                continue

            frame = parse_frame(data)
            if not frame:
                continue

            idx, dbm, max_hz = strongest_bin_info(frame)
            rx_label = f"RX{frame['rx'] + 1}"
            print(
                f"{rx_label} center={frame['center_hz']}Hz sr={frame['samplerate']}Hz "
                f"bins={frame['bin_count']} max={dbm:.1f}dBm@{int(max_hz)}Hz ts={frame['timestamp_ms']}"
            )

            if args.print_bins:
                # Print all bins in a compact single line
                print("bins:", " ".join(f"{v:.1f}" for v in frame['bins']))

            received += 1
            if args.frames > 0 and received >= args.frames:
                break
    except KeyboardInterrupt:
        pass
    finally:
        sock.close()

    return 0


if __name__ == '__main__':
    sys.exit(main())
