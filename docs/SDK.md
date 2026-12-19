# Forge SDK

A small standard-library Python SDK is available at `forge_sdk.py`. It can be imported into an owner-authorized local project without starting the web launcher.

## Read-only device information

```python
from forge_sdk import TvClient
import json

tv = TvClient("192.168.50.23")  # example address; replace with your own TV's IP
print(json.dumps(tv.report(), indent=2))
```

This prints a field-allowlisted hardware report, not the full raw endpoint response.

## Pair once in the running process

```python
from forge_sdk import TvClient

tv = TvClient("192.168.50.23")  # example only
tv.pair()                     # read the PIN on your own TV
tv.send_key("volume_up")      # example of an allowlisted key
```

Alternatively supply an existing token from a process environment variable. Never commit a token, PIN, raw device response or personal config. Credentials are retained in the active client object and not saved by default.

## Methods

| Method | Purpose |
|---|---|
| `TvClient(ip, port=7345, token="")` | Connect to an explicit LAN address; ports 7345/9000 only |
| `pair()` | Interactive, owner-confirmed PIN pairing |
| `report()` | Privacy-filtered compatibility report |
| `power_state()` | Authenticated read-only status if available |
| `send_key(name)` | Allowlisted remote key: up, down, left, right, ok, back, home, volume_up, volume_down, mute, input, channel_up, channel_down |
| `switch_input("hdmi1")` | Request a supported HDMI input using the fresh current-input hash |
| `launch(namespace, app_id, message="")` | Request a documented native app configuration or a known web application |

The SDK uses a fixed numeric private-network destination, no redirects/proxies and the TV's local HTTPS API. It is experimental and permits the TV's local non-matching certificate. Do not run it against another person's device or use it as a public proxy. App IDs and key behavior vary by model. A success response is not proof of a visible result.

Example script: [examples/inspect_tv.py](../examples/inspect_tv.py).
