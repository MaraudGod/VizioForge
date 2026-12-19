# Forge Core — persistent local hosting

Core runs VizioForge without an interactive Terminal or a laptop that must stay open. It is a Python service on an **always-on local computer**, not installed firmware. Use an existing Linux computer, Raspberry Pi, or compatible NAS environment; no specific purchase is needed. The commands below target Python 3.10+ on Linux or macOS (owner-only POSIX file permissions are required). A sleeping laptop cannot serve Core.

## Set up once

1. Choose an always-on device on the same trusted LAN as the TV.
2. Reserve both devices' IPv4 addresses in your router's DHCP settings. Core's stable URL depends on the host keeping its address. No port forwarding, public IP, VPN tunnel or cloud credentials are required.
3. Download or clone VizioForge. From its directory on the host, run:

```sh
python3 forge_core.py setup --tv YOUR_TV_IP
```

Enter the PIN shown on your TV. Optional: pass `--config YOUR_DESIGN.local.json` to import your Studio export, `--port 8745` for the fixed local service port, or `--api-port 9000` if appropriate. Setup does not launch or install anything on the TV. It writes an owner-only profile to `~/.config/vizioforge/core.local.json` (not the checkout). It stores the paired token as plaintext protected by mode 0600, a private session path, the host/TV addresses and your design; do not share it.

```sh
python3 forge_core.py run
```

In a second terminal on that host:

```sh
python3 forge_core.py status
python3 forge_core.py open
python3 forge_core.py link
```

`status` shows only power, categorized input and app. `open` checks that the local server is serving before it asks the TV to open. `link` prints the private Studio URL to an interactive terminal; Studio is restricted to a browser on the actual host (not other LAN clients). Applied designs are automatically saved in the private profile. For headless hosts, use an exported design at setup, or use a browser on the host via an available local desktop/remote desktop; no remote Studio access is enabled by default.

When the host restarts, the same URL and design are available once Core starts. The TV might need a manual `open` afterwards. Core does not change the physical Home button.

## Start automatically on Linux

The included user-level systemd service runs without root privileges. These commands assume the checkout is exactly `~/VizioForge`, Python is at `/usr/bin/python3`, and the distribution supports systemd user services. If necessary adjust the unit's paths before installation. Stop any manually running Core first.

```sh
mkdir -p ~/.config/systemd/user
cp ~/VizioForge/deploy/vizioforge.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now vizioforge.service
systemctl --user status vizioforge.service
```

For Linux systems that support user lingering, `loginctl enable-linger "$USER"` allows the user manager to start at boot without an interactive login; it may require administrator authorization depending on policy. This is an optional host configuration change. The service retries after a failure and should be run on a device that is not configured to suspend. On macOS, Core can be run manually while awake; this release does not install a launchd service. NAS/container environments need the same LAN reachability and the stable host IP, so container network layouts are not yet supported out of the box.

```sh
# Stop or remove the Linux service
systemctl --user disable --now vizioforge.service
```

If desired, remove the sample unit and reload the manager. The private profile is left intact. Stop Core before removing that profile if you want to discard the saved pairing; also revoke the paired device using the TV's pairing controls if available. For manual runs, Ctrl+C stops Core. The physical VIZIO Home button is always the exit path from the custom screen.

## Experimental restoration on wake (opt-in)

After manual launch works, try `python3 forge_core.py run --on-wake` instead of the default run. For a systemd service, edit the installed unit's ExecStart to append `--on-wake`, then reload and restart. This behavior is **not yet verified on real hardware**. The observer:

1. Requires a successful read explicitly reporting standby; a timeout does not count.
2. Allows a bounded 45-second settling window from the most recent confirmed standby sample for transient unknown app/input responses or transport loss. It requires two consecutive on-state samples that identify both SmartCast input and stock Home.
3. Rechecks those conditions immediately before making the one launch request.
4. Disarms after a launch, an unknown power state or API rejection, route change, active non-stock app/input, or expiration. A later physical Home press must not cause a repeated launch.

The foreground log reports confirmed standby, waiting for stock Home, confirmation, or the cancellation reason. Transient startup uncertainty never authorizes launching by itself.

The observer never sends a power-on request or switches an HDMI input. Firmware status can be stale and there is a small check/launch race, so automatic restoration cannot guarantee zero interruption; keep it disabled if that matters. A TV whose API goes offline in standby will not qualify for automatic restoration. Try Quick Start only if desired (higher standby energy use); the setting does not guarantee API availability. Use `status` on your own hardware to establish the actual behavior. See [standalone research](STANDALONE.md).

## Experimental reconnect restoration (alternative opt-in)

Some retail TVs stop accepting SmartCast API connections during standby. In this case confirmed-standby restoration cannot work. Try the separate reconnect mode instead:

```sh
python3 forge_core.py run --on-reconnect
```

Start the service with the TV **on**, wait for the reachable message, turn the TV off normally, and keep it off until the service logs a sustained API outage. Then turn the TV back on normally. Core requires at least three consecutive transport failures spanning at least 20 seconds after an observed on state, followed by two consecutive on/SmartCast/stock-Home samples. The final recheck prevents most unexpected switches. The mode disarms after one request or if stock Home cannot be confirmed. It does not control power or treat API/authentication rejection as an outage. Brief disconnects and ordinary Home button use do not trigger restoration.

This is strictly opt-in: an extended Wi-Fi outage can look identical to standby, and a check/launch race is possible. It may switch the TV if it reconnects while stock Home is active, even without a power cycle. It deliberately does not restore after starting the service when a TV is already offline. Choose only one automatic restoration mode. Press Ctrl+C to stop a foreground service. To enable at boot, append the selected flag to the local systemd user unit as described above.

On the initial V555-G4 beta hardware, the API was initially unreachable in standby, and after a normal power-on the API returned on/SmartCast/stock-Home. A later test with the VPN disconnected returned explicit standby while TCP remained reachable. The reconnect-only policy is offline-tested; the separate Forge Resume mode has one owner-confirmed successful restoration on this model.

## Forge Resume (experimental, explicit opt-in)

A V555-G4 test showed that the power API can report unknown just before becoming unreachable, then show on/SmartCast/unknown with a blank screen when powered back on. A manual Core `open` recovered the custom launcher. Forge Resume is designed to recover this specific interrupted-session case. The first owner-confirmed V555-G4 automatic restoration with v0.4.0 used the stock-Home branch after a sustained outage; see the [hardware observation](COMPATIBILITY.md#first-automatic-forge-resume-result). The unknown-app launch branch, repeated cycles, and other models still require validation.

```sh
python3 forge_core.py run --resume-session
```

Explicitly launch the current Core page using `open` in another terminal. Wait for `Forge Resume: own launcher session observed; monitoring` before turning off the TV. Only this mode enables a tiny same-origin heartbeat from the TV page every four seconds while the document is visible. Core stores only the latest timestamp in RAM, not an activity history, and the endpoint accepts only the paired TV source address, the private session route and an empty JSON object. Studio previews cannot send presence.

The observer requires a recent heartbeat together with on/SmartCast/Conjure before it can qualify an interruption. It accepts confirmed standby or at least three consecutive transport failures spanning at least 20 seconds. A transitional unknown power response before the outage is allowed for a limited period, but unknown power alone does not arm restoration. After power returns it requires SmartCast input and two stock-Home or three unknown-app samples, then checks the same conditions again and verifies the page is not responding before sending one fixed launcher request. The startup window is bounded to 60 seconds after on is first observed. If the own page is already responding, a known native app/other input or an unidentified Conjure app is active, the route changes, or the state check fails, it skips relaunch. It cannot send a power-on command.

**Unknown app is ambiguous.** There is no definitive signal that the TV is displaying a blank screen; an active app may be misreported, and a long network outage may be indistinguishable from a power cycle. Enable only if you are comfortable with one possible unexpected switch after an interruption to your own Forge session. It is not enabled by default, and cannot guarantee no interference. Use the stricter `--on-wake` or `--on-reconnect` modes if you do not want unknown-app restoration. Stop Core or use default `run` to disable it. Only one automatic mode may be selected.

## VPNs and changing LAN addresses

Many VPN clients can block or redirect private network routes. Core can coexist with a VPN when the VPN permits access to the TV's local network and the TV can reach Core's saved LAN address; it cannot work with every VPN configuration. Look for a VPN's **Allow LAN access**, **Local network sharing**, or authorized split-tunnel setting. Do not disable a kill switch or organization-managed security policy. Core does not change VPN routes, firewall rules, or operating system networking settings.

```sh
python3 forge_core.py doctor
```

This reports whether the selected route source matches the saved host, whether the listening port appears available, and whether a TCP connection to the TV succeeds. It sends no SmartCast credentials; if the route changed it skips the TV connection test. A listening Core service will normally cause the port to show in-use. `doctor --show-addresses` prints the private local source and saved host only to your interactive Terminal; do not post those addresses.

When the route is blocked or differs while Core is running, its guarded API client stops sending requests rather than sending the pairing token via the unexpected route. Reconnect detection resets and will not count a detected route change as a TV power cycle. Its HTTPS socket uses the configured local source address. These precautions do not guarantee that a VPN or OS never changes routing mid-request. The local network is still trusted and the certificate is not verified. Fix the network configuration first.

If you deliberately changed the physical LAN address (e.g. a DHCP renewal or move to Ethernet), stop Core and use:

```sh
python3 forge_core.py doctor --show-addresses
python3 forge_core.py rebind --host YOUR_VERIFIED_LAN_IP
```

Only use your actual LAN interface address, not a VPN-assigned tunnel IP. The new address must match the OS-selected source route, be a supported private IPv4 address, and allow a local listener. The owner is responsible for identifying the correct interface; never run rebind merely to suppress a VPN mismatch. Rebinding preserves the TV address, token, session path and design but changes the launcher URL. Start Core again and explicitly open the launcher. If the TV itself gets a new IP, reserve it or pair a new profile separately. No public relay, remote VPN access, port forwarding or arbitrary destination IP is enabled.

## Privacy and failures

No credentials or local URLs are printed in background service logs. The browser never receives the paired token. Core refuses overly permissive or symlinked profile files and will not re-pair automatically. The persistent path is a secret on a trusted network, not a replacement for TLS. Never expose Core or the TV API to the internet. If a host address changes, restore the reserved address or use the explicit rebind command after verifying the physical interface. A TV firmware update may invalidate authentication or change app IDs; verify independently.


## Forge Return (experimental)

In Studio Design, enable **Return to Forge after leaving an app or website** and save. This independent opt-in requires a running Forge Core. It is disabled by default.

- A successful native app or website launch through Forge arms a memory-only, one-shot ticket. A website ticket targets Forge Web; a native app ticket targets Forge Home.
- Core first needs to observe the expected app identity, then two consecutive on/SmartCast/stock-Home samples and a final confirmation. An external site uses Conjure, whose app identity alone does not prove which URL rendered.
- If the native app's Back button exits to stock Home, Forge can return automatically. If Back does nothing on an external site, press the physical Home button instead. The second Home press after a successful return is unarmed and normally reaches stock VIZIO Home. The VIZIO Home tile and Studio stock Home control also cancel the ticket.
- A power transition, other input/app, sustained ambiguous state, network/API failure, replacement launch, actual Forge page arrival or eight-hour expiry cancels the ticket. No power command or firmware remapping is performed.
- Forge cannot intercept physical key events outside its own page. This is state-based restoration, not a universal Back hook. Native app and website return behavior requires hardware validation. The host still needs to stay running.

Disable the setting in Studio to restore ordinary exit behavior.
