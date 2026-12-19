# Forge Cast

Forge Cast is a host-only Studio panel with three independent ways to view authorized content on a compatible TV. The existing Web Library remains available for lightweight, remote-friendly websites.

## Share a specific webpage (Mac)

1. Open Forge Studio, then **Forge Cast**.
2. Pick a saved website or type its HTTPS address.
3. Choose **Open share window**. If your browser opens a tab, move that tab into its own window.
4. In macOS Control Center, choose Screen Mirroring and the TV. When macOS offers sharing choices, choose the single window and select the page's window. If window selection is unavailable, the system may offer mirroring the entire display instead.

The page is rendered and controlled by the Mac browser. Forge does not capture your desktop, inject into the page, or choose a sharing target on your behalf. If a compatible video provides its own AirPlay control, use that to share the video alone. On iPhone or iPad, use Safari's player or Apple's Control Center; Studio itself remains restricted to the Core host.

## Private media playback

Choose an MP4 (H.264 video/AAC audio recommended) or MP3 file up to 1 GiB. The browser sends the chosen file to the local Forge server; it is staged in a temporary file rather than committed, included in the design profile, or sent to a Forge cloud. Only the host and paired TV may access the randomized LAN URL. To release it, use Clear file, replace it, or stop Core. One previous file and one incoming file may briefly coexist during replacement.

- **AirPlay:** in Safari, start playback and use the AirPlay button when available. Apple's native picker asks you to choose the target. Some media and receivers cannot play the selected source.
- **TV Player:** opens a remote-friendly Forge page directly on the TV to play the staged file. Use the on-screen Play/Pause, seek and Back to Forge controls. No added dependency. Firmware decoding support varies.
- **Google Cast:** optionally send a staged file or direct public HTTPS MP4/MP3 URL to the paired TV's Google Cast receiver. Forge does not mirror arbitrary pages with this method.

Direct HTTPS video/audio links can also be loaded in the Studio player. The host never proxies them and does not parse websites or obtain hidden stream URLs. Use media you have permission to play. Protected playback, authentication, codecs, CORS and receiver limitations may prevent playback.

## Optional Google Cast

The basic launcher, TV Player and AirPlay controls do not require a pip package. If you want Google Cast, use Python 3.11 or newer and install the optional adapter in an isolated environment:

```sh
cd VizioForge
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-cast.txt
.venv/bin/python forge_core.py run --resume-session
```

Stop any previously running Core server before starting the new one. The same owner-only profile is used; no new pairing should be necessary. The adapter uses only the paired LAN IP at port 8009, checks the OS route and does not discover or scan nearby devices. Select Google Cast, confirm playback on the television and use the controls when the receiver reports the expected Forge media session. The optional dependency is not necessary to validate Mac window sharing.

## Return to Forge

Stop Apple screen mirroring or AirPlay from Apple's controls. For Google Cast, use Stop if the session is confirmed. For TV Player, select Back to Forge or press the physical Home button. The **Return to Forge** button in Studio explicitly requests the custom home screen. No automated interception of other apps or playback is attempted.

## Compatibility

Mac screen mirroring was reported working on the project's first V555-G4. The new panel, temporary media routes and adapter have offline tests, but specific-window mirroring, AirPlay media, TV Player codecs and Google Cast must be validated on physical hardware. All these paths require an available media source and do not install Forge into VIZIO Home.

References: [Apple window sharing and mirroring](https://support.apple.com/guide/mac-help/mchld7e543a0/mac), [Safari AirPlay media controls](https://developer.apple.com/documentation/webkitjs/adding_an_airplay_button_to_your_safari_media_controls), [PyChromecast](https://github.com/home-assistant-libs/pychromecast), [Google Cast supported media](https://developers.google.com/cast/docs/media).
