using System;
using System.IO;
using System.Text;

namespace PowerSDR.Networking
{
    // Compact wire format for streaming panadapter/spectrum frames to remote clients.
    // Binary layout produced by Serializer:
    // [4 bytes] Magic 'PSDR'
    // [1 byte]  WireVersion
    // [1 byte]  Rx (1 or 2)
    // [8 bytes] CenterFrequencyHz (Int64)
    // [4 bytes] LowHz (Int32 relative to center, e.g., -48000)
    // [4 bytes] HighHz (Int32 relative to center, e.g., +48000)
    // [4 bytes] SampleRate (Int32)
    // [8 bytes] TimestampUnixMs (Int64)
    // [4 bytes] BinCount (Int32)
    // [N*4]     Dbm array (N floats, little-endian)
    internal sealed class SpectrumFrame
    {
        public const byte WireVersion = 1;

        public byte Rx; // 1 or 2
        public long CenterFrequencyHz;
        public int LowHz;
        public int HighHz;
        public int SampleRate;
        public long TimestampUnixMs;
        public int BinCount;
        public float[] Dbm;
    }

    internal static class SpectrumFrameSerializer
    {
        private static readonly byte[] Magic = Encoding.ASCII.GetBytes("PSDR");

        public static byte[] ToBinary(SpectrumFrame f)
        {
            if (f == null) throw new ArgumentNullException(nameof(f));
            if (f.Dbm == null) throw new ArgumentNullException(nameof(f.Dbm));
            if (f.BinCount != f.Dbm.Length) throw new ArgumentException("BinCount must equal Dbm.Length");

            using (var ms = new MemoryStream(4 + 1 + 1 + 8 + 4 + 4 + 4 + 8 + 4 + (f.BinCount * 4)))
            using (var bw = new BinaryWriter(ms))
            {
                // Header
                bw.Write(Magic);
                bw.Write(SpectrumFrame.WireVersion);
                bw.Write(f.Rx);
                bw.Write(f.CenterFrequencyHz);
                bw.Write(f.LowHz);
                bw.Write(f.HighHz);
                bw.Write(f.SampleRate);
                bw.Write(f.TimestampUnixMs);
                bw.Write(f.BinCount);

                // Payload (float32 little-endian)
                for (int i = 0; i < f.Dbm.Length; i++)
                    bw.Write(f.Dbm[i]);

                bw.Flush();
                return ms.ToArray();
            }
        }
    }
}
