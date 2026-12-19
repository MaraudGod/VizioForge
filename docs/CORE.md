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
2. Requires two consecutive on-state samples that identify both SmartCast input and the stock Home app.
3. Rechecks those conditions immediately before making the one launch request.
4. Disarms after a launch, unknown response, other input/app, or connection failure. A later physical Home press must not cause a repeated launch.

The observer never sends a power-on request or switches an HDMI input. Firmware status can be stale and there is a small check/launch race, so automatic restoration cannot guarantee zero interruption; keep it disabled if that matters. A TV whose API goes offline in standby will not qualify for automatic restoration. Try Quick Start only if desired (higher standby energy use); the setting does not guarantee API availability. Use `status` on your own hardware to establish the actual behavior. See [standalone research](STANDALONE.md).

## Experimental reconnect restoration (alternative opt-in)

Some retail TVs stop accepting SmartCast API connections during standby. In this case confirmed-standby restoration cannot work. Try the separate reconnect mode instead:

```sh
python3 forge_core.py run --on-reconnect
```

Start the service with the TV **on**, wait for the reachable message, turn the TV off normally, and keep it off until the service logs a sustained API outage. Then turn the TV back on normally. Core requires at least three consecutive transport failures spanning at least 20 seconds after an observed on state, followed by two consecutive on/SmartCast/stock-Home samples. The final recheck prevents most unexpected switches. The mode disarms after one request or if stock Home cannot be confirmed. It does not control power or treat API/authentication rejection as an outage. Brief disconnects and ordinary Home button use do not trigger restoration.

This is strictly opt-in: an extended Wi-Fi outage can look identical to standby, and a check/launch race is possible. It may switch the TV if it reconnects while stock Home is active, even without a power cycle. It deliberately does not restore after starting the service when a TV is already offline. Choose **one** of `--on-wake` or `--on-reconnect` (not both). Press Ctrl+C to stop a foreground service. To enable at boot, append the selected flag to the local systemd user unit as described above.

On the initial V555-G4 beta hardware, the API was unreachable in standby, and after a normal power-on the API returned on/SmartCast/stock-Home. The new reconnect policy is offline-tested; automatic restoration on hardware has not yet been demonstrated.

## Privacy and failures

No credentials or local URLs are printed in background service logs. The browser never receives the paired token. Core refuses overly permissive or symlinked profile files and will not re-pair automatically. The persistent path is a secret on a trusted network, not a replacement for TLS. Never expose Core or the TV API to the internet. If a host address changes, restore the reserved address or stop Core and create a new profile. A TV firmware update may invalidate authentication or change app IDs; verify independently.
