# Security policy

VizioForge is a hobbyist local-network launcher for owner-authorized devices. It is experimental software, not a hardened public service.

## Local trust boundary

- Use only on TVs you own or have express permission to control.
- Do not forward the TV API or launcher port to the internet.
- The bridge holds an authentication token in memory only. It does not embed it in the webpage, log it, upload it, or store it by default. The explicit Forge Core setup saves the token and stable session path in an owner-only (0600) file under an owner-only (0700) directory outside the repository. This is filesystem-protected plaintext, not an encrypted keychain; do not share, sync, or commit it.
- TV API requests use HTTPS on a fixed private IPv4 address and disable redirects and proxies. They accept the TV's locally mismatched certificate, so a malicious LAN participant is out of scope.
- The browser-to-bridge connection is HTTP and not encrypted. It is restricted to the TV and host addresses, a random path, matching Host headers, JSON POST requests (plus explicitly bounded media uploads) and fixed actions.
- Forge Resume, only when explicitly enabled, accepts a TV-only empty heartbeat through the existing private path and keeps only its latest timestamp in memory. It never records a browsing history or transmits telemetry. Unknown-app restoration can still interrupt an app incorrectly reported by firmware; this mode is disabled by default.
- Forge Studio and its control endpoints are available only from the host address. The TV preview endpoint is host-only and never sends live commands. JSON designs contain only user-selected appearance settings and app slugs; review exported files before sharing.
- Core checks its saved source address before TV requests and binds its HTTPS socket to that address. It does not alter VPN policy or guarantee routing against changes mid-request. Core requires fixed host and TV LAN addresses; reserve both in the router to avoid reaching a different device. It never opens a port on the router or forwards a remote request.
- Keep the unique session URL private, keep the host updated, and stop the bridge when it is not needed.

Do not post tokens, PINs, serials, network addresses, raw device responses, identifying screenshots or config files containing personal information. If you suspect a credential has been disclosed, revoke/remove the paired device using the TV's own account or pairing controls where available and re-pair. Do not rely on removing a GitHub commit to retract a published secret.

## Report a vulnerability

Please use GitHub's private vulnerability-reporting feature if enabled. If it is not enabled, open an issue requesting a private communication channel without posting exploit details or secrets. Include the affected version, impact, sanitized reproduction and a proposed mitigation if available.

Do not test attacks against televisions or networks you do not own or administer. This repository does not distribute exploit payloads or proprietary firmware.

Forge Web stores user-chosen HTTPS bookmarks privately. The bridge launches only saved bookmark IDs and does not retrieve external content. Domain validation is not DNS or redirect verification. External sites run in the TV runtime and are untrusted; never put pairing tokens, personal access links or secrets into bookmarks or share exported designs without review.

Photo backgrounds are decoded, downsized and JPEG-encoded by the owner’s Studio browser; the bounded JPEG payload is stored in the private Core profile and served only to the authorized host/TV session. Photos are omitted from design exports and should not be committed. Forge Return is opt-in, RAM-only and does not intercept remote events or issue power commands.

Network tests are same-LAN, TV-origin-only, bounded and retain results in RAM. App artwork is opt-in: the host requests only the fixed HTTPS VIZIO catalog and HTTPS raster references on approved VIZIO domains (no redirects, credentials, or arbitrary owner-supplied URLs). The private cache uses owner-only permissions; public source includes no proprietary app artworks or personal photos. Gallery size is limited to six compressed JPEGs; Studio design exports omit the images. Profile and artwork remain outside the repository.

Forge Cast stages one explicitly selected MP4/MP3 (at most 1 GiB) in an anonymous temporary file outside the repository; media is not included in the private design, logs or exports. A random media ID, exact Host and allowed host/TV source addresses protect the byte-range endpoint. Replacement and clear revoke new requests; already-open streams may finish. Normal shutdown closes the temporary file. Direct HTTPS media is handed to the chosen player or receiver; Forge never proxies, extracts or downloads it. Optional PyChromecast only connects to the paired private TV address and checks the route before requests. Transport is local-network trust, not a hardened multi-user media server. Do not stage sensitive media on untrusted networks.
