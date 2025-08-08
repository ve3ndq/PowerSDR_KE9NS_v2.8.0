using System;
using System.Collections.Generic;
using System.Net;
using System.Net.Sockets;
using System.Threading;

namespace PowerSDR.Networking
{
    // UDP unicast server: listens for client HELLOs on Port, registers sender endpoints, and
    // broadcasts frames to all registered clients. Prunes inactive clients.
    internal sealed class SpectrumUdpPublisher : IDisposable
    {
        private readonly UdpClient _udp;
        private readonly Thread _recvThread;
        private readonly object _sync = new object();
        private readonly Dictionary<IPEndPoint, DateTime> _clients = new Dictionary<IPEndPoint, DateTime>();
        private volatile bool _running;

        public int Port { get; }

        public SpectrumUdpPublisher()
        {
            Port = SpectrumPublishingConfig.Port;
            _udp = new UdpClient(Port);
            _udp.Client.ReceiveTimeout = 500; // ms
            _running = true;
            _recvThread = new Thread(ReceiveLoop) { IsBackground = true, Name = "SpectrumUdpPublisher.Recv" };
            _recvThread.Start();
        }

        private void ReceiveLoop()
        {
            var any = new IPEndPoint(IPAddress.Any, 0);
            while (_running)
            {
                try
                {
                    byte[] data = _udp.Receive(ref any);
                    if (data == null) continue;
                    bool accept = true;
                    if (SpectrumPublishingConfig.RequireHelloPrefix)
                    {
                        var prefix = System.Text.Encoding.ASCII.GetBytes(SpectrumPublishingConfig.HelloPrefix ?? "");
                        accept = data.Length >= prefix.Length;
                        if (accept && prefix.Length > 0)
                        {
                            for (int i = 0; i < prefix.Length; i++)
                            {
                                if (data[i] != prefix[i]) { accept = false; break; }
                            }
                        }
                    }
                    if (accept)
                    {
                        lock (_sync)
                        {
                            if (_clients.Count < SpectrumPublishingConfig.MaxClients || _clients.ContainsKey(any))
                                _clients[any] = DateTime.UtcNow;
                        }
                    }
                }
                catch (SocketException) { /* timeout or closed */ }
                catch (ObjectDisposedException) { break; }
                catch { /* ignore */ }

                // Periodically prune inactive clients
                try
                {
                    if (SpectrumPublishingConfig.RegistrationTimeoutSeconds > 0)
                    {
                        var cutoff = DateTime.UtcNow.AddSeconds(-SpectrumPublishingConfig.RegistrationTimeoutSeconds);
                        lock (_sync)
                        {
                            var toRemove = new List<IPEndPoint>();
                            foreach (var kvp in _clients)
                                if (kvp.Value < cutoff) toRemove.Add(kvp.Key);
                            foreach (var ep in toRemove) _clients.Remove(ep);
                        }
                    }
                }
                catch { }
            }
        }

        public void Broadcast(byte[] payload)
        {
            if (payload == null || payload.Length == 0) return;
            List<IPEndPoint> targets;
            lock (_sync)
                targets = new List<IPEndPoint>(_clients.Keys);
            foreach (var ep in targets)
            {
                try { _udp.Send(payload, payload.Length, ep); }
                catch { /* best-effort */ }
            }
        }

        public void Dispose()
        {
            _running = false;
            try { _udp?.Close(); } catch { }
        }
    }
}
