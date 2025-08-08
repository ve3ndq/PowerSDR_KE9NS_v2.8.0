using System;
using System.Net;

namespace PowerSDR.Networking
{
    // Simple configuration holder for networking. In a later step we'll bind these to UI/Settings.
    internal static class SpectrumPublishingConfig
    {
        // Global on/off
        public static bool Enabled = false;

        // Transport selection
        public static bool UseUdp = true; // prefer UDP by default

        // Common
        public static int Port = 49490;
        public static int ThrottleFps = 10; // maximum frames per second to publish

    // UDP server (unicast) options
    // Clients must send any datagram (e.g., "PSDR-HELLO") to register and will receive frames back to that source endpoint.
    public static bool MulticastEnabled = false; // disabled per requirement
    public static int RegistrationTimeoutSeconds = 30; // drop clients that stop heartbeating
    public static bool RequireHelloPrefix = true;
    public static string HelloPrefix = "PSDR-HELLO"; // required prefix if RequireHelloPrefix is true
    public static int MaxClients = 32;

        // TCP options (kept for possible fallback)
        public static IPAddress BindAddress = IPAddress.Any; // for TCP listener if used later
    }
}
