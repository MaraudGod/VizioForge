# Standalone research: can VizioForge live on the TV?

**Research status:** an external, always-on LAN host is implemented in [Forge Core](CORE.md). A verified retail-TV-only installation, automatic boot hook, and replacement of the VIZIO Home button are still open questions. No root or firmware writes are part of the research.

## What the evidence tells us

| Path | What is known | Status |
|---|---|---|
| Hosted Conjure app | Local SmartCast API opens the supplied URL inside the TV web runtime. Retail app-launch behavior is supported by VIZIO developer examples. | Original V555-G4 prototype observed working |
| Durable local Core service | Same URL, pairing and design on a continuously available LAN host. | Implemented; offline-tested |
| Wake restoration | Power, current app and current input can be read on some firmware; actual standby visibility varies. | Experimental; needs physical validation |
| Reconnect restoration | When the API disappears during standby, a sustained outage followed by on/SmartCast/stock-Home can qualify for an opt-in launch. | Offline-tested; needs physical validation |
| Inline data URL | A tiny literal HTML document might be accepted by Conjure without fetching a server. The launcher may reject the URL or the runtime may block it. | V555-G4: API accepted, screen black; no visible rendering |
| Web offline caching | Service workers normally need HTTPS or a loopback origin, which the plain LAN HTTP host does not supply. Even caching would not establish a boot hook or local authenticated native-app control. | Separate future research |
| Packaged web app | Developer-enabled VIZIO environments report ZIP sideload support; retail distribution is controlled by VIZIO. | No verified retail method |
| Firmware-native Home replacement | No supported retail API establishing persistence has been found. | Not implemented |

An installed launcher must solve **both** serving its own content and launching at boot. A cached or inline static page alone cannot establish durable native-app control. Do not put a TV pairing token in a data URL, HTML, public web host or browser storage. We do not recommend disabling signature checks, changing firmware or entering factory menus.

## Partner route

VIZIO offers an [app submission and partner program](https://www.vizio.com/en/content-partners). A developer-enabled installation is distinct from retail app listing or boot registration. The next native-install research milestone is to request documented developer access and test a minimal, nonpersistent package on an authorized development device. Do not assume the developer ZIP procedure is available on a retail TV. Forge Cast is a complementary playback feature, not a native-install workaround.

## Experiment A: inert inline page (no Mac server)

After pairing with Core, use:

```sh
python3 forge_core.py probe-inline
```

This sends a fixed tiny HTML data URL through the already documented Conjure app-launch request. No scripts, external resources, persistence changes, or credentials are included in that page. Run only on a TV you own. Look for the heading "VizioForge Offline Probe." A success reply alone counts as inconclusive. Press the physical Home button to exit. If a prior Core session is running, use `python3 forge_core.py open` to return to it.

If visibly rendered, test whether the page remains visible while the host sleeps, whether returning to stock Home and powering off/on restores it, and whether the stock UI remains available. An inline page might stay only for the current app process; it cannot control native apps by itself. Do not try arbitrary URL schemes or device files.

## Experiment B: wake observability

While the TV is on, then off with the remote, then back on, run:

```sh
python3 forge_core.py status
```

Record the categorized output each time. Only explicit `standby` qualifies for the Core wake observer. If the API becomes unavailable, do not treat it as power-off confirmation. Test again in Quick Start mode only if the owner chooses, as it increases standby energy use. A successful response in standby does not by itself prove current app state is reliable after wake.

## Initial V555-G4 observations

On the first owner-reported retail test (model group 185, firmware 2.600.596.0-10), Core paired successfully. The inline probe returned an accepted launch, and the read-only status identified Conjure, but the owner saw a black screen. After standby, the API returned unavailable and a TCP connection to its normal port timed out. After normal power-on the API reported on, SmartCast input and stock Home. The exact power-mode setting was not independently recorded. A later test with the VPN disconnected yielded explicit standby, SmartCast input and unknown app, with TCP reachable. The first wake restoration attempt did not visibly launch the custom screen; a bounded settling policy was added for further testing. A later controlled trace showed on/Conjure, then unknown power, then unavailable, then on/SmartCast/unknown app with a blank display. An explicit Core open command restored VizioForge visibly on the TV. This confirms manual Core hosting and recovery, not automatic restoration. Forge Resume was implemented specifically for this trace. In a subsequent v0.4.0 test, the owner observed automatic restoration approximately five seconds after powering on, and the service log recorded an outage, unknown app transitioning to stock Home, a restore request, and the renewed launcher heartbeat. This is an owner-confirmed single automatic restoration on the always-on LAN host, not proof of standalone installation or a verified unknown-app launch. See [compatibility](COMPATIBILITY.md#first-automatic-forge-resume-result).

## Community hardware matrix

Record only model, firmware, API version, Conjure version (from `launcher.py --inspect`) and these results:

- [ ] Core profile created using TV PIN; service running; `open` visibly displays launcher.
- [ ] Shut down the computer used to design/export the theme (Core must be hosted elsewhere); launcher app shortcuts still work.
- [ ] Restart Core host; previous design and local launcher URL remain valid; explicitly open if necessary.
- [ ] Power TV off/on with Core default mode; record whether it preserves the page.
- [ ] Observe standby API reachability and current app/input categories.
- [ ] Test opt-in restoration; verify it does not relaunch repeatedly after returning Home manually.
- [ ] Test wake into HDMI and a native app; verify no unexpected switch.
- [ ] Inline probe accepted and visibly rendered? Does it survive host sleep, Home exit or TV restart?
- [ ] Stock Home, native streaming apps and inputs still work independently.

Use the compatibility issue template. Never post profile data, private session URLs, IP addresses, PINs, tokens, unique identifiers or unfiltered screenshots. Report negative results too. No tested model may be advertised as standalone until both independent rendering and boot behavior have been demonstrated.

## References

- [get-air/vizio: Smart app cast / Conjure](https://github.com/get-air/vizio) — hosted URL, no demonstrated permanent installation.
- [VIZIO SmartCast deployment reference](https://github.com/socialvibe/truex-ctv-web-reference-app/blob/develop/platforms/Vizio/README.md) — retail app launch versus development-enabled debugging.
- [TV Labs SmartCast documentation](https://docs.tvlabs.ai/platform/platforms/smartcast) — developer device ZIP installation, not proof of retail support.
- [Dolby SPOTT](https://ott.dolby.com/spott_releases/index.html) — VIZIO web URL rather than installable package.
- [VIZIO V555-G4 user manual](https://cdn.vizio.com/user-manual/PDF/2019/TV/UM/V555-G4_V705-G1_V755-G4_UM-ENG.pdf) — Quick Start, Eco Mode and physical Home.
- [Exiva SmartCast API](https://github.com/exiva/Vizio_SmartCast_API) and [vizaio](https://github.com/raman325/vizaio) — read-only power, app and input state.
- [MDN secure contexts](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Secure_Contexts) — secure-context limitation for service workers.

The Forge Core policy and probe are independent VizioForge implementations based on these publicly documented operations.
