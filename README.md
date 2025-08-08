# PowerSDR_KE9NS_v2.8.0

Based on the last version of FlexRadio PowerSDR v2.7.2

Ke9ns V2.8 is a highly modified version of that PowerSDR software

see ke9ns.com\flexpage.html#GPLREV for revision history since 2.7.2 Written in C# (PowerSDR), C (DttSP), C++(PowerMate)

Currently compiled under VS2022 (including C and C++ and C# modules) and .NET 4.8


IMPORTANT: To make sure this project will compile and run correctly, go to ke9sn.com/flexpage.html then download and install the full PowerSDR ke9ns v2.8.0 installer (Orange button)
This will make sure all DLLs and EXEs are in the correct locations ahead of time.

Then in Visual Studio, Clone this github project (https://github.com/ke9ns/PowerSDR_KE9NS_v2.8.0) 
You may need to upgrade the Toolset for "DttSP" and "PowerMate" projects

Set the "DttSP" and "powerMaate" properties: Configuration manager Release, Any CPU, and to build only PowerSDR (platform x86)
Set "PowerSDR" properties Build configuration = Release, Platform=x86
Set "PowerSDR" References->add reference->Project Solution->check the "PowerMate" but not the "DttSP". Click OK to close

Now open the installed PowerSDR folder: (C:\Program Files (x86)\FlexRadio Systems\PowerSDR v2.8.0) and COPY ALL the DLL's from here into the ..\bin\Relase\ folder for your project.
There are a bunch of DLLs that there is no soure code for and are not present in the github project.

You should now be able to hit the VS2022 "Start" button and run PowerSDR

Darrin Kohn KE9NS


## UDP Spectrum Publisher (experimental)

This branch adds a lightweight UDP publisher that streams panadapter/spectrum data to remote clients in real time.

- Transport: UDP unicast server (no multicast)
- Topology: Clients “register” by sending a small HELLO datagram to the server port and receive spectrum frames back to their source address/port
- Throttling: Per-RX FPS cap (default 10 fps)
- Coverage: RX1 and RX2 (when available)

### How to enable

1) Run PowerSDR and open Setup
2) Go to the new Networking tab → “Spectrum UDP Publisher”
3) Check “Enable UDP Spectrum Publishing”
4) Set Port (default 49490) and FPS (default 10)
5) Keep “Require HELLO Prefix” enabled unless you need open registration; default HELLO text is `PSDR-HELLO`

Clients should send a HELLO datagram to the configured port and repeat periodically (e.g., every 10–15 seconds). Inactive clients are pruned after a timeout (default 30 seconds).

### Wire format (one frame per UDP datagram)

Little-endian binary payload. Header fields are followed by a contiguous array of float32 dBm bins.

- Magic: 4 bytes ASCII `PSDR`
- Version: uint8 (currently 1)
- Rx: uint8 (0 = RX1, 1 = RX2)
- CenterFrequencyHz: int64
- LowHz: int32 (left span edge relative to center; usually negative)
- HighHz: int32 (right span edge relative to center; usually positive)
- SampleRate: int32 (Hz)
- TimestampUnixMs: int64
- BinCount: int32 (N)
- Data: N × float32 (dBm per bin)

Notes:
- Center frequency is CW-pitch-aware in CW modes so the displayed tone aligns with panadapter data.
- One UDP datagram contains exactly one frame.

### Minimal sample client (Python 3)

Use this to verify end-to-end streaming from another machine on the same LAN. Replace `SERVER_IP` and `PORT` if needed.

```python
import socket, struct, time

SERVER_IP = "127.0.0.1"   # PowerSDR machine IP
PORT = 49490              # Match Setup → Networking → Port
HELLO = b"PSDR-HELLO"

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.settimeout(5)

# Register (and keep sending heartbeat every ~10s)
sock.sendto(HELLO, (SERVER_IP, PORT))

def recv_frame():
	data, _ = sock.recvfrom(65535)
	off = 0
	if data[:4] != b"PSDR":
		return None
	off += 4
	ver = data[off]; off += 1
	rx = data[off]; off += 1
	center, = struct.unpack_from('<q', data, off); off += 8
	low, = struct.unpack_from('<i', data, off); off += 4
	high, = struct.unpack_from('<i', data, off); off += 4
	sr, = struct.unpack_from('<i', data, off); off += 4
	ts_ms, = struct.unpack_from('<q', data, off); off += 8
	n, = struct.unpack_from('<i', data, off); off += 4
	fmt = '<' + ('f'*n)
	bins = struct.unpack_from(fmt, data, off)
	return {
		'ver': ver, 'rx': rx, 'center': center, 'low': low, 'high': high,
		'samplerate': sr, 'timestamp_ms': ts_ms, 'bin_count': n,
		'bins': bins,
	}

try:
	while True:
		try:
			frame = recv_frame()
			if frame:
				print(f"RX{frame['rx']+1} {frame['center']} Hz, bins={frame['bin_count']}, dBm[0]={frame['bins'][0]:.1f}")
		except socket.timeout:
			# re-heartbeat to stay registered
			sock.sendto(HELLO, (SERVER_IP, PORT))
except KeyboardInterrupt:
	pass
```

### Troubleshooting

- No frames? Confirm you enabled the publisher and the port matches on both ends.
- Firewalls: Allow inbound UDP on the configured port on the PowerSDR machine.
- Keep HELLO enabled (default) to avoid unsolicited packet reflection.
