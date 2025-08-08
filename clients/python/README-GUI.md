# GUI Spectrum Viewer for PowerSDR (Linux)

A lightweight PyQtGraph-based viewer for the UDP Spectrum Publisher feature you just added to PowerSDR.

Features:
- RX1/RX2 overlay with separate colors
- Live FPS and drop counters
- Zero-copy parsing of frames, low-latency rendering

## Install (Linux)

Create/activate a virtual environment (optional) and install deps:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -U pip
python3 -m pip install -r requirements.txt
```

If your distro packages Qt separately, you may prefer using system packages:
- Debian/Ubuntu: `sudo apt install python3-pyqt5 python3-pyqtgraph`

## Run

Enable UDP Spectrum Publisher in PowerSDR (Setup → Networking), then from this folder:

```bash
python3 gui_spectrum_viewer.py --server 192.168.1.50 --port 49490
```

Optional flags:
- `--hello` (default: `PSDR-HELLO`)
- `--heartbeat` seconds (default: 10.0)

## Tips
- If you see no data, confirm your Linux box can ping the PowerSDR host and that the publisher port is open.
- Ensure the HELLO prefix matches the one set in PowerSDR if you changed it.
- Try reducing the FPS in PowerSDR if your network or CPU is busy.
