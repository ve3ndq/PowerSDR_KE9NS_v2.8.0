#!/usr/bin/env python3
"""
GUI Spectrum Viewer (Linux) for PowerSDR KE9NS UDP Spectrum Publisher

- Receives UDP spectrum frames (see README.md for wire format)
- Renders live spectrum for RX1 and RX2 using PyQtGraph (fast)
- Minimal controls for IP/port, RX selection, FPS and drop counters

Prereqs (Linux):
  python3 -m pip install -r requirements.txt

Run:
  python3 gui_spectrum_viewer.py --server 192.168.1.50 --port 49490

"""

import argparse
import socket
import struct
import sys
import threading
import time
from dataclasses import dataclass
from typing import Optional, Tuple, Dict, Any

from PyQt5 import QtCore, QtWidgets
import pyqtgraph as pg

MAGIC = b"PSDR"


@dataclass
class SpectrumFrame:
    ver: int
    rx: int
    center_hz: int
    low_hz: int
    high_hz: int
    samplerate: int
    timestamp_ms: int
    bin_count: int
    bins: Tuple[float, ...]


def parse_frame(data: bytes) -> Optional[SpectrumFrame]:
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

    expected = off + 4 * n
    if n <= 0 or len(data) < expected:
        return None

    bins = struct.unpack_from('<' + ('f' * n), data, off)
    return SpectrumFrame(ver, rx, center_hz, low_hz, high_hz, samplerate, ts_ms, n, bins)


class UdpReceiver(QtCore.QObject):
    frameReceived = QtCore.pyqtSignal(object)  # emits SpectrumFrame
    statsUpdated = QtCore.pyqtSignal(int, int)  # frames, drops

    def __init__(self, server_ip: str, port: int, hello: str = 'PSDR-HELLO', heartbeat_s: float = 10.0):
        super().__init__()
        self.server = (server_ip, port)
        self.hello = hello.encode('utf-8', errors='ignore')
        self.heartbeat_s = heartbeat_s
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name='UdpReceiver', daemon=True)
        self._frames = 0
        self._drops = 0

    def start(self):
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._thread.join(timeout=1.0)

    def _run(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(2.0)
        last_hello = 0.0

        def send_hello():
            nonlocal last_hello
            try:
                sock.sendto(self.hello, self.server)
                last_hello = time.time()
            except Exception:
                pass

        send_hello()
        bufsize = 65535

        while not self._stop.is_set():
            now = time.time()
            if now - last_hello >= self.heartbeat_s:
                send_hello()

            try:
                data, _ = sock.recvfrom(bufsize)
            except socket.timeout:
                continue
            except OSError:
                break

            frame = parse_frame(data)
            if frame is None:
                self._drops += 1
                self.statsUpdated.emit(self._frames, self._drops)
                continue

            self._frames += 1
            self.frameReceived.emit(frame)
            if self._frames % 50 == 0:
                self.statsUpdated.emit(self._frames, self._drops)

        try:
            sock.close()
        except Exception:
            pass


class SpectrumPlot(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QtWidgets.QVBoxLayout(self)

        self.plot = pg.PlotWidget()
        self.plot.setBackground('k')
        self.plot.showGrid(x=True, y=True, alpha=0.2)
        self.plot.setLabel('bottom', 'Frequency', units='Hz')
        self.plot.setLabel('left', 'Level', units='dBm')
        layout.addWidget(self.plot)

        ctrl = QtWidgets.QHBoxLayout()
        self.chk_rx1 = QtWidgets.QCheckBox('Show RX1')
        self.chk_rx1.setChecked(True)
        self.chk_rx2 = QtWidgets.QCheckBox('Show RX2')
        self.chk_rx2.setChecked(True)
        self.lbl_fps = QtWidgets.QLabel('FPS: 0.0')
        self.lbl_stats = QtWidgets.QLabel('Frames: 0 Drops: 0')
        ctrl.addWidget(self.chk_rx1)
        ctrl.addWidget(self.chk_rx2)
        ctrl.addStretch(1)
        ctrl.addWidget(self.lbl_fps)
        ctrl.addSpacing(12)
        ctrl.addWidget(self.lbl_stats)
        layout.addLayout(ctrl)

        self.curve_rx1 = self.plot.plot(pen=pg.mkPen('c', width=1))
        self.curve_rx2 = self.plot.plot(pen=pg.mkPen('m', width=1))

        self._last_time = time.time()
        self._frame_counter = 0

        self.rel_x_cache: Dict[Tuple[int, int, int], Tuple[float, ...]] = {}

    def update_stats(self, frames: int, drops: int):
        self.lbl_stats.setText(f'Frames: {frames} Drops: {drops}')

    def on_frame(self, frame: SpectrumFrame):
        self._frame_counter += 1
        now = time.time()
        dt = now - self._last_time
        if dt >= 1.0:
            fps = self._frame_counter / dt
            self.lbl_fps.setText(f'FPS: {fps:.1f}')
            self._frame_counter = 0
            self._last_time = now

        # Precompute relative frequency axis for (n, low, high)
        key = (frame.bin_count, frame.low_hz, frame.high_hz)
        rel = self.rel_x_cache.get(key)
        if rel is None:
            n = frame.bin_count
            if n > 1:
                hz_per_bin = (frame.high_hz - frame.low_hz) / (n - 1)
            else:
                hz_per_bin = 0.0
            rel = tuple(frame.low_hz + i * hz_per_bin for i in range(n))
            self.rel_x_cache[key] = rel

        # Absolute frequency axis for this frame
        x = [frame.center_hz + r for r in rel]
        y = frame.bins

        if frame.rx == 0 and self.chk_rx1.isChecked():
            self.curve_rx1.setData(x, y)
        elif frame.rx == 1 and self.chk_rx2.isChecked():
            self.curve_rx2.setData(x, y)
        # If hidden, avoid stale lines when toggled off
        if frame.rx == 0 and not self.chk_rx1.isChecked():
            self.curve_rx1.clear()
        if frame.rx == 1 and not self.chk_rx2.isChecked():
            self.curve_rx2.clear()


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, server: str, port: int, hello: str, heartbeat: float):
        super().__init__()
        self.setWindowTitle('PowerSDR UDP Spectrum Viewer')
        self.resize(1000, 600)

        self.viewer = SpectrumPlot()
        self.setCentralWidget(self.viewer)

        self.receiver = UdpReceiver(server, port, hello, heartbeat)
        self.receiver.frameReceived.connect(self.viewer.on_frame)
        self.receiver.statsUpdated.connect(self.viewer.update_stats)
        self.receiver.start()

    def closeEvent(self, ev):
        try:
            self.receiver.stop()
        except Exception:
            pass
        ev.accept()


def main() -> int:
    ap = argparse.ArgumentParser(description='GUI Spectrum Viewer for PowerSDR')
    ap.add_argument('--server', required=True, help='PowerSDR host/IP')
    ap.add_argument('--port', type=int, default=49490, help='UDP port (default 49490)')
    ap.add_argument('--hello', default='PSDR-HELLO', help='HELLO prefix (default PSDR-HELLO)')
    ap.add_argument('--heartbeat', type=float, default=10.0, help='HELLO interval seconds (default 10)')
    args = ap.parse_args()

    app = QtWidgets.QApplication(sys.argv)
    # Nice dark theme out of the box
    pg.setConfigOptions(antialias=True)

    win = MainWindow(args.server, args.port, args.hello, args.heartbeat)
    win.show()
    return app.exec_()


if __name__ == '__main__':
    sys.exit(main())
