# Changelog

## 0.9.0 — Forge Cast

- Separate Studio Cast panel with saved-page selection and an isolated browser window for macOS window sharing.
- Native Safari AirPlay device picker for supported media; OS-level screen/window selection remains user-controlled.
- Temporary local MP4/MP3 upload (up to 1 GiB), byte-range streaming and remote-friendly TV Player, with explicit return to Forge.
- Optional PyChromecast connection confined to the paired TV, with direct media load, playback status, play/pause/seek/stop and no network discovery.
- Direct HTTPS MP4/MP3 links, never proxied or extracted from webpages by the host.
- Tests covering media validation, privacy boundary, range requests, dedicated-window UI and adapter control ownership. Apple screen mirroring has been owner-observed on V555-G4; new Cast modes await physical validation.

## 0.8.0 — Layout Studio and photo gallery

- Independent header and subtitle fields, retaining the title-based default header.
- Private six-photo gallery with individually adjustable framing, optional gentle zoom and adjustable 5–120 second slideshow interval. Existing single-photo profiles migrate without re-pairing.
- Independent App Lineup and Quick Access editors with checkboxes, add/remove controls, reordering, and seven tile sizes. Grids wrap with a fixed gap and scroll with remote focus.
- Add native apps, Web Library, saved website bookmarks, HDMI, network benchmark, volume, mute, channel and input-menu shortcuts. No raw command entry or additional unverified native app IDs.
- Preserve a stock Home escape control even when every tile is hidden; direct web tiles return to Forge Home when the experimental return policy succeeds.
- Bounds and tests for large private profiles, photo delivery, custom tile validation, simulated controls and slideshow rotation. Physical hardware validation is pending.

## 0.7.0 — Framing, artwork and network diagnostics

- Editable 16:9 photo framing with drag, horizontal/vertical controls and zoom; retains source photo and supports up to 1920×1920 before compression.
- Private, optional catalog artwork import from approved VIZIO HTTPS hosts, local raster overrides and original globe icon. No app artwork bundled.
- Bounded TV-origin LAN benchmark (download, upload, HTTP latency), results in Studio, preview does not simulate measurements. AirPlay version and Ethernet capability when reported.
- AirPlay and native network testing guides; externally hosted catalog availability and physical TV benchmark still need validation.

## 0.6.0 — Forge Return and Studio refresh

- Back navigation within Forge Web; optional bounded, one-shot stock-Home return after an observed Forge-launched app/site, without intercepting the physical remote. Hardware validation pending.
- Remove legacy message tile; migrate older designs without losing saved bookmarks or pairing.
- Shortcut remove/add controls and movable Web Library tile; stock VIZIO Home retained.
- Six distinct lightweight canvas animations, reduced-motion support, motion toggle, and private locally resized photo wallpapers.
- Avoid locking a threading event directly inside the Core signal handler for graceful shutdown.
- New offline tests for return policy, profile migration, photo validation and access boundaries.

## 0.5.0 — Forge Web

- Owner-configured HTTPS website bookmarks in Studio, a separate remote-friendly TV Web Library, and editable order.
- Bookmark launches use the paired local API; no proxy, scraping, bundled streaming directory or raw URL action.
- Offline simulated bookmark launches, private Core persistence, and cancellation of session restoration when intentionally leaving Forge through its controls.
- Added validation, regression tests and a website compatibility guide. Physical website playback and remote behavior still need validation.

## 0.4.0 — Forge Resume (experimental)

- Separate opt-in session restoration based on TV-only, RAM-only page presence, confirmed previous Conjure session, standby/sustained outage, and bounded SmartCast startup observation.
- Covers the observed unknown-power transition and on/SmartCast/unknown-app blank-screen case with explicit opt-in and final safety checks.
- Manual Core launch, recovery and one automatic Forge Resume restoration confirmed by the V555-G4 owner; other modes and hardware remain unverified.
- Nine additional offline regression tests for session eligibility, presence access, one-shot recovery, expiration and cancellation.

## 0.3.3 — Wake startup settling

- Allow a bounded 45-second window after confirmed standby for transient unknown app/input state or connection loss, without launching until two consecutive stock-Home samples.
- Stop immediately for native apps, HDMI, route change or expired window.
- Emit categorized wake state transitions and use a shorter read-only observer timeout.
- Document the hardware-confirmed standby response; restoration remains experimental.
- Four new wake-policy regression tests.

## 0.3.2 — LAN route diagnostics

- New privacy-safe `doctor` and explicit `rebind --host` commands.
- Core requests check the configured host source and bind the HTTPS socket to that local address; detected route changes pause and reset reconnect restoration.
- VPN LAN-access troubleshooting, without modifying VPN settings or broadening the private IPv4 trust boundary.
- Five new offline tests for route checks, socket source binding, diagnostics and preserving profile data.

## 0.3.1 — Reconnect detection

- Optional `run --on-reconnect` uses sustained API transport loss and confirmed stock Home after reconnection; the default remains manual.
- Shorter read-only status timeout and no unnecessary reads when the TV is unreachable.
- First V555-G4 inline rendering and standby observations documented; reconnect launch still needs physical validation.
- New offline regression tests for outage duration, one-shot behavior, rejection, flapping and native-app protection.

## 0.3.0 — Forge Core

- Durable local pairing and stable session URL, with private atomic profile storage and persistent Studio designs.
- Optional Linux user service for a continuously available host; manual launch checks host reachability.
- Categorized read-only power/input/app status and experimental one-shot wake restoration.
- Inert inline HTML probe and documented retail standalone research matrix.
- Additional offline tests for profile security, failed persistence, and non-interrupting wake policy.

Core is not a TV firmware modification. Wake restoration and inline rendering still require real-hardware verification.

## 0.2.0 — the Forge suite

- Forge Studio: interactive visual editor, app visibility/order, six palettes, session configuration and JSON import/export.
- Host-only Forge Remote: directional controls, volume, mute, channel, stock Home, native apps and HDMI.
- Forge Diagnostics: structured read-only compatibility output in the CLI and Studio.
- Standalone Python SDK with allowlisted remote actions and an example.
- Expanded knowledge base and shared theme gallery.
- Preview actions isolated from the live TV; additional offline route and state tests.

New features are implemented and offline-tested but require hardware validation. Remote key mappings can vary.

## 0.1.0 — initial community release

- Local PIN pairing and in-memory authentication.
- Read-only, privacy-filtered compatibility report.
- Matrix-inspired custom home with three selectable themes and customizable text.
- Physical remote focus navigation, native streaming shortcuts, HDMI request actions and stock Home fallback.
- Offline preview mode with simulated actions.
- Local-IP, secret-path, fixed-action and same-origin bridge restrictions.
- Initial V555-G4 prototype compatibility report, docs and offline tests.

Known limitations: public build and individual app IDs require hardware validation; no firmware changes, root access or persistent Home replacement.
