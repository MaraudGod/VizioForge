# Protocol and architecture

VizioForge uses a local host as a small authenticated bridge. It requests the television's web-app launcher to display HTML/CSS/JavaScript; it does not mirror a computer's screen or run a separate TV operating system.

    Physical remote
          |
          v
      TV web runtime ------ HTTP (local session URL) ----> VizioForge host
          ^                                                    |
          |                                                    |
          +---------------- HTTPS SmartCast API + AUTH ---------+

The local server binds to the route's source IPv4 address, uses a random per-session path, serves a fixed set of files, checks client address and Host headers, and accepts a limited set of action names. The interactive host keeps the token in memory. Optional Forge Core stores the token in an owner-only local profile. The browser never receives the TV token.

## Read and write operations

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /state/device/deviceinfo | Compatibility report from an allowlist of fields |
| PUT | /pairing/start | Start user-confirmed PIN challenge |
| PUT | /pairing/pair | Complete pairing using displayed PIN |
| PUT | /app/launch | Open supported local app configurations or the hosted UI |
| PUT | /key_command/ | Request one allowlisted remote key |
| GET | /app/current | Categorize foreground app, discard private MESSAGE |
| GET | /state/device/power_mode | Optional authenticated read-only power state |
| GET | /menu_native/dynamic/tv_settings/devices/current_input | Obtain current input and fresh HASHVAL |
| PUT | /menu_native/dynamic/tv_settings/devices/current_input | Request one of the supported HDMI inputs |

Forge Studio is served to the host computer only; its preview route simulates actions while the separate Remote tab can send allowlisted real commands when paired. No raw API console or arbitrary proxy is exposed. Conjure launcher configuration is namespace 4, app ID "17", with the local URL in MESSAGE. The local browser action accepts known slugs only; the UI does not get direct unrestricted access to the API.

The TV may use a locally non-matching HTTPS certificate. The client intentionally accepts it only for the explicit private numeric TV address and disables proxies and redirects. This does not protect against a malicious actor on the same LAN; use a trusted network.

## Forge Core

Core retains a stable private session URL, port, and profile. Its default mode never switches apps automatically. An opt-in observer checks confirmed standby followed by stock Home and SmartCast input; see [Core](CORE.md) and [standalone research](STANDALONE.md).

## Research references

- [Exiva SmartCast API documentation](https://github.com/exiva/Vizio_SmartCast_API) — pairing, app-launch and input API.
- [get-air/vizio](https://github.com/get-air/vizio) — Conjure launch configuration, local SmartCast client and constraints.
- [couch-tv's VIZIO notes](https://github.com/Seagey/couch-tv/blob/main/docs/VIZIO.md) — model-dependent app IDs and web-launcher behavior.
- [openHAB input-name compatibility issue](https://github.com/openhab/openhab-addons/issues/21237) — input CNAME vs display name, fresh hash.
- [VIZIO developer deployment notes](https://github.com/socialvibe/truex-ctv-web-reference-app/blob/develop/platforms/Vizio/README.md) — retail app-launch and developer-debugger distinction.

- [Legacy remote-key mapping discussion](https://community.home-assistant.io/t/vizio-tv-integration/372376) — mapping references for remote controls; physical results may vary by firmware.

These are protocol and catalog references. VizioForge's launcher and interface are independently authored, not a fork or redistributed firmware image. Neither successful pairing nor app launching implies root access.
