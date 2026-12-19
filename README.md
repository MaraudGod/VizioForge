# VizioForge

**Your TV. Your home screen. Your rules.**

VizioForge is an unofficial, local-first toolkit for customizing compatible VIZIO SmartCast TVs. It renders a custom home interface in the TV's own Conjure web runtime, uses the original remote, and opens native streaming apps through the local SmartCast API.

No root required. No firmware flashing. No cloud service. No Python dependencies.

> **Early release — v0.1.0.** The prototype has been demonstrated on one V555-G4. The generalized toolkit, individual app IDs, and other models need community testing. This is a hosted launcher, not a permanent TV OS replacement.

## What you can build

- A Matrix-inspired, animated television home screen with a live clock.
- Three selectable themes: Matrix, Amber, Ice.
- Your own title and message screen, with no changes to the source required.
- Remote D-pad and OK navigation, streaming shortcuts, HDMI controls and access to stock VIZIO Home.
- A read-only, privacy-filtered compatibility report for testing new TV models.
- An offline local-browser demonstration that never contacts a television.

## Get started

You need a compatible VIZIO SmartCast TV, a computer on the **same trusted local network**, and Python 3.10+.

1. On your TV, open **Settings → System → System Information → Network Information**. Note the private IPv4 address.
2. Download or clone this repository. Open Terminal (macOS/Linux) or PowerShell (Windows) in that folder.
3. Start the launcher:

   ```sh
   python3 launcher.py --tv YOUR_TV_IP
   ```

   On Windows, use `py -3 launcher.py --tv YOUR_TV_IP`. Replace the placeholder with the IP you found on your own TV.

4. The TV should display a four-digit pairing PIN. Enter it **locally** at the hidden prompt.
5. The TV should open VizioForge. Use the physical remote's directional buttons and OK.

Keep the program running on your computer. Press Enter in its Terminal to relaunch VizioForge after opening a native app; enter `q` to stop. Your remote's physical Home button returns to the manufacturer's home screen.

### Make it yours

```sh
python3 launcher.py --tv YOUR_TV_IP --title "Cinema Room" --theme ice
python3 launcher.py --tv YOUR_TV_IP --title "Living Room" --theme amber --message "Movie night!"
```

Or copy `config.example.json` to `config.local.json`, edit the settings, then run:

```sh
python3 launcher.py --tv YOUR_TV_IP --config config.local.json
```

The local config is ignored by Git. Customize the source under `web/` for more control. Keep the built-in app action allowlist and remote navigation contract intact when editing.

### Preview without hardware

```sh
python3 launcher.py --preview --theme matrix
```

Open the printed local URL in any browser. Use keyboard arrows and Enter. App actions are simulated; no TV connection or pairing occurs.

### Check compatibility without pairing

```sh
python3 launcher.py --tv YOUR_TV_IP --inspect
```

This uses a read-only SmartCast endpoint and prints an explicit set of hardware/software fields. It omits serial numbers, device identifiers, advertising IDs, IP/MAC addresses, cast names and credentials.

## Documentation

| Guide | Purpose |
|---|---|
| [Getting started](docs/GETTING_STARTED.md) | Setup, pairing, preview, custom themes and troubleshooting |
| [Compatibility](docs/COMPATIBILITY.md) | Hardware testing, limitations and reporting a result |
| [Protocol notes](docs/PROTOCOL.md) | How the local API and web launcher work |
| [Security](SECURITY.md) | Trust boundaries, credentials and disclosure |
| [Contributing](CONTRIBUTING.md) | Tests, feature proposals, and privacy-safe reports |
| [Changelog](CHANGELOG.md) | Changes by release |

## Project direction

VizioForge is intended to be a **learning resource and modding toolkit**, not just one pre-designed dashboard. The first milestone is a reversible, reproducible and beginner-accessible launcher. Future ideas include a graphical theme editor, a verified device-specific app catalog, more input/remote integrations, and explicit opt-in re-launch automation.

Firmware/root research is a separate, hardware-specific topic. This release does not modify firmware, unlock bootloaders, bypass service restrictions or implement an automatic takeover.

## Important limitations

- Devices, API ports, app IDs and Conjure availability vary by model and firmware.
- A successful API reply means the request was accepted, not necessarily that the requested app visibly launched.
- Native streaming apps use their normal accounts and service availability; VizioForge does not supply or circumvent them.
- The local host must stay reachable. There is no permanent Home-button replacement in this release.
- Only use this project on TVs you own or have explicit permission to administer. Do not port-forward its API or launcher.

MIT licensed. VizioForge is an independent community project and is not affiliated with or endorsed by VIZIO, Walmart, or streaming services. Names are used to identify compatible platforms and applications.
