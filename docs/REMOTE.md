# Forge Remote

Open the printed Forge Studio URL on the computer hosting VizioForge and select **Remote**.

The available actions are directional keys, OK, Back, stock Home, volume up/down, mute, input-cycle, channel up/down, the native app catalog and three HDMI input requests. Use **Return to custom home** to request the VizioForge launcher again.

The browser controls communicate with the host bridge; the TV credential is not present in the browser. The Remote tab is host-only, not a globally accessible mobile remote. Do not expose the session URL or bridge port to another network.

In offline preview mode every control is simulated. In live mode remote key mappings and app identifiers are hardware-dependent. A TV can acknowledge a legacy remote command without visibly performing it, so verify on the physical screen. The classic mapping on some newer Vizio OS devices may differ.

No factory reset, update, service-menu, firmware-writing, root, or arbitrary raw command controls are included. Use the physical remote if a key is unsupported. The link is credited in [protocol notes](PROTOCOL.md).
