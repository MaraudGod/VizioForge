# Getting started

## 1. Identify your TV

Open the TV's System Information screen and note its model, firmware and private network IPv4 address. The exact menu may vary. Keep the TV powered on and ensure the computer running VizioForge uses the same trusted local network. Guest Wi-Fi or client isolation may prevent devices from talking to each other.

Do not publish a photo of this entire information screen: it can contain serial numbers, MAC addresses and other device identifiers.

## 2. Check Python

Run `python3 --version` (macOS/Linux) or `py -3 --version` (Windows). Python 3.10 or newer is required. No external Python package is needed.

## 3. Inspect safely

Run `python3 launcher.py --tv YOUR_TV_IP --inspect`. Replace the placeholder with your own TV address. If the current port is unreachable, try `--api-port 9000` for older firmware. The output is generated using a field allowlist, not a raw JSON dump. Review it before posting anywhere.

## 4. Pair and launch

Run `python3 launcher.py --tv YOUR_TV_IP`. Look at the TV and enter the PIN at the local hidden terminal prompt. Do not post PINs or tokens in an issue, screenshot, message, or shared file.

If the PIN has expired, restart the launcher to start a new challenge. If you've already paired with a trusted SmartCast client, you can reuse a token from the `TV_AUTH` environment variable. Never hardcode it or put it into Git. The default flow stores the token in process memory only; a new process may require pairing again.

The first successful launch displays the custom homepage. The app cards send fixed local actions to the bridge, which requests the TV's native app. The browser does not receive the SmartCast authentication token.

## 5. Customize

Copy the example config to a new file named `config.local.json`. Edit the title, theme and app lineup. The themes are `matrix`, `amber`, `ice`, `violet`, `ember` and `mono`. Launch with `--config config.local.json`.

For a visual workflow, open the printed Forge Studio URL and edit your design, preview it, reorder app shortcuts, then launch the TV. See [Forge Studio](STUDIO.md). For more advanced design changes, edit `web/index.html`, `web/style.css` and `web/app.js`. The server reads these assets at startup; restart it after editing. Preview with `--preview`. Remember older TV browsers may not support cutting-edge CSS or JavaScript. Keep the page lightweight and use the directional remote focus behavior.

For app ID experiments, modify the `APPS` tuple in `launcher.py`. Change only app configurations from a trusted, documented source. App IDs and namespaces vary; verify the visible result on your own TV.

## Troubleshooting

| Symptom | Try |
|---|---|
| No response from API | Confirm TV is on, IP is correct, LAN isolation is off and API port is correct. |
| Pairing PIN missing | Close an existing pairing dialog, then restart the process. |
| API accepts launch but nothing appears | The model may not support the Conjure launcher, or the host may be unreachable. Confirm firewall allows the local Python server only on your trusted network. |
| UI appears but native app does not open | App ID, region or model-specific configuration may differ. Open stock VIZIO Home using the physical remote. |
| UI loses connection | Keep the computer awake, prevent IP changes during the session, restart the server and relaunch. |
| Need to return to custom home | Enter in the running launcher terminal. |
| Need to return to original home | Press Home on the actual remote. Stop the server with q or Ctrl+C. |

If a system firewall asks about accepting inbound connections, restrict any allowance to your trusted local network. Do not open router WAN ports or publish the unique session URL. Some TVs may not be compatible even when pairing works; never proceed by flashing firmware as a troubleshooting step for this launcher.
