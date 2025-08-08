# Python UDP Spectrum Client

A minimal Python 3 client for Linux to receive UDP spectrum frames from PowerSDR KE9NS v2.8.0.

## Prerequisites
- Python 3.8+

## Usage

1) Enable the UDP Spectrum Publisher in PowerSDR:
   - Setup → Networking → "Spectrum UDP Publisher"
   - Enable, set Port (default 49490), and leave HELLO as `PSDR-HELLO`.

2) From Linux, run:

```bash
python3 udp_spectrum_client.py --server <POWERSDR_IP> --port 49490
```

Optional flags:
- `--frames N`    Stop after N frames (default: run forever)
- `--print-bins`  Print all dBm bins (verbose)
- `--hello TEXT`  HELLO prefix if you changed it in PowerSDR
- `--heartbeat S` HELLO interval seconds (default 10)

## Example

```bash
python3 udp_spectrum_client.py --server 192.168.1.50 --port 49490 --frames 50
```

You should see lines like:

```
RX1 center=7150000Hz sr=48000Hz bins=2048 max=-73.2dBm@7145000Hz ts=1723123456789
```

If you see no output, confirm the server IP/port, firewall rules, and that the publisher is enabled.
