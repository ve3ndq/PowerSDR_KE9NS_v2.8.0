using System;

namespace PowerSDR.Networking
{
    internal static class SpectrumPublishService
    {
        private static readonly object _gate = new object();
        private static SpectrumUdpPublisher _udp = null;
        private static DateTime _lastRx1 = DateTime.MinValue;
        private static DateTime _lastRx2 = DateTime.MinValue;

        private static bool ShouldSend(bool rx2)
        {
            if (!SpectrumPublishingConfig.Enabled || !SpectrumPublishingConfig.UseUdp)
                return false;

            int fps = SpectrumPublishingConfig.ThrottleFps;
            if (fps <= 0) fps = 10;
            var minInterval = TimeSpan.FromSeconds(1.0 / fps);
            var now = DateTime.UtcNow;
            if (rx2)
            {
                if (now - _lastRx2 < minInterval) return false;
                _lastRx2 = now;
            }
            else
            {
                if (now - _lastRx1 < minInterval) return false;
                _lastRx1 = now;
            }
            return true;
        }

        private static void EnsureStarted()
        {
            if (_udp != null) return;
            lock (_gate)
            {
                if (_udp == null && SpectrumPublishingConfig.Enabled && SpectrumPublishingConfig.UseUdp)
                    _udp = new SpectrumUdpPublisher();
            }
        }

        public static void PublishPanadapter(byte rx, long centerHz, int lowHz, int highHz, int sampleRate, float[] dbm)
        {
            if (dbm == null || dbm.Length == 0) return;
            bool isRx2 = (rx == 2);
            if (!ShouldSend(isRx2)) return;
            EnsureStarted();
            if (_udp == null) return;

            var frame = new SpectrumFrame
            {
                Rx = rx,
                CenterFrequencyHz = centerHz,
                LowHz = lowHz,
                HighHz = highHz,
                SampleRate = sampleRate,
                TimestampUnixMs = (long)(DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()),
                BinCount = dbm.Length,
                Dbm = dbm,
            };

            byte[] payload = SpectrumFrameSerializer.ToBinary(frame);
            _udp.Broadcast(payload);
        }

        public static void Stop()
        {
            lock (_gate)
            {
                try { _udp?.Dispose(); } catch { }
                _udp = null;
            }
        }
    }
}
