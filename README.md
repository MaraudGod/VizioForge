# VizioForge

**Your TV. Your home screen. Your rules.**

![VizioForge — local-first SmartCast customization](docs/assets/banner.jpg)

**An open-source, local-first customization toolkit for compatible VIZIO SmartCast televisions.** Design a launcher, run it in your TV's own web runtime, control your native apps, and learn the protocol — without flashing firmware or installing a third-party TV OS.

`Python 3.10+` · `No required pip dependencies` · `MIT` · `v0.9.0`

> Experimental community project. The original core prototype ran on a V555-G4. Studio, remote, themes, SDK and Forge Core are implemented and offline-tested. Manual Core launch, recovery, and one automatic Forge Resume power-cycle test were owner-confirmed on V555-G4. Other models, restoration modes and app-preservation scenarios need hardware validation. This is a network-hosted launcher, **not** a permanent Home-button replacement.

## The Forge suite

| Tool | What it does |
|---|---|
| **Forge Core** | Always-on LAN host, persistent private pairing/design, optional experimental standby/reconnect/session restoration |
| **Forge Cast** | Share a chosen browser window through macOS AirPlay; play private MP4/MP3 files in a TV player or compatible AirPlay/optional Google Cast receiver. |
| **Forge Studio** | Visual editor with an interactive, simulated TV preview; customize every header label, theme, private photo slideshow, app artwork, app lineup and Quick Access layout; import/export JSON designs |
| **Forge Return** | Optional one-shot return to Forge when stock Home is observed after a Forge-launched app or site; no global remote key interception |
| **Forge Home** | Native TV web-runtime launcher supporting the physical remote, streaming shortcuts and HDMI navigation |
| **Forge Web** | Private, editable website bookmarks with remote-friendly tiles and direct HTTPS launches through the TV runtime ([guide](docs/WEB.md)) |
| **Forge Themes** | Six distinct animated backgrounds with [shareable presets](themes/): Matrix, Amber, Ice, Violet, Ember, Mono |
| **Forge Remote** | Host-browser D-pad, volume, mute, channels, stock Home, app and HDMI controls |
| **Forge Network** | TV-origin LAN download/upload and HTTP latency benchmark; results on TV and in Studio ([guide](docs/NETWORK.md)) |
| **Forge Diagnostics** | Read-only, privacy-filtered compatibility reporting; inspect before pairing |
| **Forge SDK** | Importable, dependency-free Python client for documented local SmartCast operations |
| **Forge Knowledge Base** | The practical guides, architecture notes, security boundaries and hardware results that explain how it works |

## Quick start

1. On the TV, find its private IPv4 address under **Settings → System → System Information → Network Information**.
2. Download this repository using **Code → Download ZIP** (or clone it). Open Terminal in the extracted folder.
3. Make sure Python 3.10 or newer is available and the TV and computer are on the same trusted LAN.

```sh
python3 launcher.py --tv YOUR_TV_IP
```

On Windows use `py -3 launcher.py --tv YOUR_TV_IP`. Replace the placeholder with the TV's own address. Type the 4-digit PIN displayed on the TV when prompted.

The TV receives the custom home screen. The terminal also prints a **Forge Studio** URL for the computer running VizioForge. Open that URL in a browser to edit the home screen visually, then click **Launch on TV**. Keep the host running. Enter in the terminal relaunches the custom home; the TV's physical Home button returns to stock VIZIO Home.

### Try it before connecting any TV

```sh
python3 launcher.py --preview
```

Open the printed Studio URL. The design editor, app placement, six themes, preview and remote UI work without a television; actions are simulated. Preview clicks never trigger real TV controls even if Studio is used in a live session.

### Customize from the terminal

```sh
python3 launcher.py --tv YOUR_TV_IP --title "Cinema Room" --theme violet
python3 launcher.py --tv YOUR_TV_IP --config themes/ember.json
python3 launcher.py --tv YOUR_TV_IP --diagnose
```

- `--inspect`: field-allowlisted hardware report; no pairing required.
- `--diagnose`: structured reachability and compatibility report; no automatic pairing.
- `--config`: reuse an exported design; personal designs use a Git-ignored `*.local.json` file.
- `--no-launch`: start the bridge/Studio without opening the launcher automatically.
- `--api-port 9000`: try the documented older API port when appropriate.

## Photo framing and genuine app artwork

Add up to six photos in Studio Design. Select each thumbnail and drag the 16:9 preview or use the position/zoom controls. Choose a 5–120 second slideshow interval and optional gentle zoom. The resized photos stay private, each crop remains editable, and existing single-photo designs still work. Adjust the app and Quick Access tile sizes independently; the grids wrap and scroll with remote navigation. Toggle, reorder or add native apps, web bookmarks and supported TV tools. Customize the large heading, top header and subtitle independently. In Studio **Artwork**, explicitly fetch available app images from VIZIO's public catalog over HTTPS, or upload permitted local artwork. Images are cached privately rather than redistributed in the repository; the catalog can be unavailable, and unreadable or missing artwork has a text fallback. Web Library uses an original globe icon.

## AirPlay and network diagnostics

For complex websites, open **Forge Cast** in Studio, select a saved page or enter an HTTPS address, then open a dedicated window and share that window with macOS AirPlay. Forge Cast also provides a private local media player, Safari AirPlay selection and optional Google Cast playback. See [Forge Cast](docs/CAST.md) and [AirPlay](docs/AIRPLAY.md). In Forge Studio Diagnostics or the TV's Network shortcut, run a bounded local throughput test; it measures the **TV-to-host LAN**, not ISP speed. See [Forge Network](docs/NETWORK.md).

## Return to Forge with the remote

Back from Forge's own Web Library returns to Forge Home. External apps and websites own their remote input; the local API does not expose the physical Back keystroke to Forge. Enable **Return to Forge after leaving an app or website** in Studio Design to opt in to Forge Return on Core. If Back exits to VIZIO Home, or you press physical Home after a confirmed Forge-launched app/site, Core attempts one return to the appropriate Forge screen. The next Home press can reach stock Home normally. This is experimental; hardware validation is needed. [Details](docs/CORE.md#forge-return-experimental).

## Forge Web: bring websites to your TV

In Studio, choose **Web Library**, add a name and an HTTPS website address, then save and launch Forge Home. Keep the movable **Web Library** tile enabled in the App lineup. Select it on the TV to see up to 12 custom website shortcuts alongside the existing native-app experience. Start with `https://example.com/` to check rendering. Forge Web is a general-purpose bookmark launcher, not a web proxy, streaming service or DRM workaround; website playback and remote support vary by site, model and firmware. Use only resources you are authorized to access. [Full guide and compatibility notes](docs/WEB.md).

## Always-on: Forge Core

Want to shut your laptop and still use your custom TV home? Run Core on an always-on **Raspberry Pi, spare Linux computer, NAS with a Linux environment, or another local host**. It keeps the same local URL and private design across service restarts. No internet-hosted TV API is needed.

```sh
python3 forge_core.py setup --tv YOUR_TV_IP
python3 forge_core.py run
```

In another terminal on that host, run `python3 forge_core.py open` to explicitly launch the home. `python3 forge_core.py link` shows the private Studio URL; `status` reports categorized TV state without credentials. The optional `run --on-wake` feature attempts one launch when a real standby-to-on transition and stock Home are observed within a bounded startup window. For TVs whose API disappears in standby, `run --on-reconnect` attempts restoration after a sustained connection outage followed by two stock-Home samples. Both are experimental and never send a power-on command. An additional opt-in `run --resume-session` mode uses a private, memory-only page heartbeat and can recover an unknown app after a previously observed Forge session and confirmed standby or a sustained outage. Network reconnects are not proof of a power cycle.

Using a VPN? Enable its permitted LAN access, then run `python3 forge_core.py doctor`. Core refuses changed routes rather than silently sending TV credentials through another network. A deliberate LAN address change can be handled with `rebind --host YOUR_LAN_IP`. See [Forge Core](docs/CORE.md) for boot service, shutdown, security and test instructions; see [standalone research](docs/STANDALONE.md) for retail-TV experiments and remaining unknowns. A permanent TV-only Home replacement is **not established**.

## Why VizioForge?

VIZIO API references and client libraries are incredibly valuable. VizioForge builds on that publicly documented protocol to bridge the gap between **what the TV can do** and **what an owner can actually build**.

| Capability | API reference | VizioForge |
|---|---|---|
| Learn request formats and endpoints | Yes | Protocol notes and source |
| Run a custom TV interface | Requires building your own software | Built-in Home |
| Design and preview without a TV | Requires separate tooling | Studio |
| Share a personal launcher safely | Manual configuration | Theme presets and local JSON export |
| Test hardware without exposing raw identifiers | Manual filtering | Allowlisted diagnostics |
| Build a Python integration | Implement or choose a client | Importable SDK |
| Contribute reproducible compatibility results | Depends on project | Dedicated issue template and reporting guide |

We credit the existing work in [protocol notes](docs/PROTOCOL.md). The goal is not to replace excellent API references or claim universal hardware compatibility. It is to make owner-directed TV customization easier, safer, more creative, and easier to contribute to.

## Knowledge base

- [Always-on Forge Core](docs/CORE.md) — keep the local host available across restarts.
- [Standalone research](docs/STANDALONE.md) — hardware experiments and limits.
- [Getting started](docs/GETTING_STARTED.md) — connect, pair, launch and troubleshoot.
- [Forge Studio](docs/STUDIO.md) — visual design and app ordering.
- [Forge Cast](docs/CAST.md) — individual-window sharing, local media and optional Google Cast.
- [Theme gallery](themes/README.md) — use and contribute theme presets.
- [Forge Remote](docs/REMOTE.md) — supported controls and firmware caveats.
- [Forge Diagnostics](docs/COMPATIBILITY.md) — test a model and share only safe fields.
- [SDK guide](docs/SDK.md) — use the Python client in an independent project.
- [Protocol and architecture](docs/PROTOCOL.md) — the local bridge and why it works.
- [Knowledge base index](docs/KNOWLEDGE_BASE.md) — learning path for TV owners and developers.
- [Security policy](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

## Architecture

```text
        Forge Studio on your computer
                  |
         private local session URL
                  |
         VizioForge host bridge   <------ TV's custom home (HTML/CSS/JS)
                  |
       owner-paired SmartCast API
                  |
       VIZIO TV + native applications
```

Your streaming apps remain native. The interactive launcher keeps its TV token in memory; optional Forge Core stores it in a private owner-only profile outside the checkout. Neither puts it in the webpage or repository. No cloud service, paid API or third-party Python package is needed.

## Development

```sh
python3 -m unittest discover -s tests -v
python3 -m py_compile launcher.py forge_sdk.py forge_core.py
node --check web/app.js
node --check web/studio.js
```

GitHub Actions runs the offline tests. The project deliberately distinguishes simulated tests from hardware observations.

## Roadmap

- [x] PIN pairing and private local bridge
- [x] TV home, six distinct theme animations and physical remote focus
- [x] Forge Studio, themed design import/export and app-order editing
- [x] Host-only remote and filtered diagnostics
- [x] Dependency-free Python SDK and public documentation
- [x] Forge Cast Studio panel, private media serving and optional receiver adapter (offline-tested)
- [ ] Confirm specific-window, AirPlay media and Google Cast compatibility on physical TVs
- [ ] Expanded real-TV compatibility matrix and verified app catalogs
- [ ] Community theme submissions and additional layout templates
- [x] Persistent Core host and opt-in, guarded standby-to-on restoration (offline-tested)
- [x] First owner-confirmed Forge Resume restoration on V555-G4
- [ ] Repeat restoration tests, verify native app/HDMI preservation, expand hardware coverage
- [ ] Verify confirmed-standby/reconnect modes and inline rendering on retail hardware
- [ ] Establish whether supported TV-only persistence is possible
- [ ] Evaluate additional VIZIO platforms and firmware versions

## Safety & limitations

Only control televisions you own or are authorized to administer. A successful API reply means a request was accepted, not necessarily that an app opened or a button behaved as expected. App IDs and key mappings differ by model, region and firmware. The host must remain reachable. No root, bootloader modification, firmware flashing, content-service bypass, or forced persistent takeover is included. Do not expose the TV API or the local session URL to the internet.

**MIT licensed.** VizioForge is independent of VIZIO, Walmart, and streaming services. Their names identify compatible platforms or applications, not an affiliation or endorsement.
