# Forge Network

Open Network from the TV Quick Access row, or Studio Diagnostics → Open test on TV. Press Run test on the television. Refresh result in Studio Diagnostics after completion. Back returns to Forge.

The benchmark originates inside the TV's web runtime, not the host's browser:

- Five small HTTP requests estimate median round-trip latency (not ICMP ping).
- Three 2 MiB downloads and two 512 KiB uploads estimate median application-layer throughput in decimal Mbps.
- Each request is bounded; errors stop that phase and unavailable values are labeled rather than invented.
- Results are held only in host memory; they are not included in exported designs. The host accepts test traffic only from the paired TV and a short-lived bounded test ticket.

This is a **LAN** benchmark, including the Forge host and router/Wi-Fi path. It is not the TV's negotiated Wi-Fi PHY rate, RSSI, ISP bandwidth, a maximum-throughput certification, or an external streaming-service benchmark. The old TV browser, CPU, host, competing traffic and small transfer sizes can affect results.

For an internet connection check, use the TV manufacturer's built-in Menu → Network → Test Connection if present (see [V555-G4 manual](https://cdn.vizio.com/user-manual/PDF/2019/TV/UM/V555-G4_V705-G1_V755-G4_UM-ENG.pdf#page=22)). The TV's own System Information → Network Information may show connection type and signal. Firmware menus vary. Forge does not fabricate readings the API has not exposed or contact an external speed-test service automatically.

The optional artwork catalog import is separate from networking diagnostics: it makes explicit HTTPS requests when the owner clicks Fetch VIZIO artwork, with no TV credentials and no automatic external logo fetch from the TV. No proprietary app artwork is bundled. Catalog format, availability and approved image hosts may change; use the per-app local upload fallback where necessary. Logos belong to their respective owners and VizioForge is not affiliated with them.

Offline tests verify routing, bounded payloads, artwork URL/size validation, private storage and result handling. TV measurements and catalog availability require hardware/live validation.
