using System;
using System.Net;
using System.Net.Sockets;
using System.Threading;

namespace PowerSDR.Networking
{
    // Minimal TCP publisher that streams SpectrumFrame binary messages to all connected clients.
    // Not started by default; wiring is done later.
    internal sealed class SpectrumPublisher : IDisposable
    {
        private readonly TcpListener _listener;
        private volatile bool _running;
        private Thread _acceptThread;
        private readonly object _sync = new object();
        private readonly System.Collections.Generic.List<TcpClient> _clients = new System.Collections.Generic.List<TcpClient>();

        public int Port { get; }
        public IPAddress BindAddress { get; }

        public SpectrumPublisher(IPAddress bind, int port)
        {
            BindAddress = bind ?? IPAddress.Any;
            Port = port <= 0 ? 49490 : port;
            _listener = new TcpListener(BindAddress, Port);
        }

        public void Start()
        {
            if (_running) return;
            _running = true;
            _listener.Start();
            _acceptThread = new Thread(AcceptLoop) { IsBackground = true, Name = "SpectrumPublisher.Accept" };
            _acceptThread.Start();
        }

        private void AcceptLoop()
        {
            try
            {
                while (_running)
                {
                    if (!_listener.Pending()) { Thread.Sleep(10); continue; }
                    var client = _listener.AcceptTcpClient();
                    client.NoDelay = true;
                    lock (_sync) _clients.Add(client);
                }
            }
            catch (SocketException) { /* ignore on shutdown */ }
            catch (ObjectDisposedException) { /* ignore */ }
        }

        public void Broadcast(byte[] payload)
        {
            if (payload == null || payload.Length == 0) return;
            lock (_sync)
            {
                for (int i = _clients.Count - 1; i >= 0; i--)
                {
                    var c = _clients[i];
                    try
                    {
                        if (!c.Connected) { _clients.RemoveAt(i); continue; }
                        var ns = c.GetStream();
                        // Prefix with length (Int32 LE) for message framing
                        var len = BitConverter.GetBytes(payload.Length);
                        ns.Write(len, 0, len.Length);
                        ns.Write(payload, 0, payload.Length);
                        ns.Flush();
                    }
                    catch
                    {
                        try { c.Close(); } catch { }
                        _clients.RemoveAt(i);
                    }
                }
            }
        }

        public void Stop()
        {
            if (!_running) return;
            _running = false;
            try { _listener.Stop(); } catch { }
            lock (_sync)
            {
                foreach (var c in _clients)
                {
                    try { c.Close(); } catch { }
                }
                _clients.Clear();
            }
        }

        public void Dispose()
        {
            Stop();
        }
    }
}
