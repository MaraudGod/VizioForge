# Forge Web

Forge Web turns the TV's existing embedded web runtime into a bookmark launcher. It does not replace the stock Home, install a browser, stream through the host, or guarantee playback.

## Add your own bookmarks

1. Start Forge Core or the one-session launcher. For Core, use `python3 forge_core.py link` to get the private Studio URL.
2. Open Studio in a browser on the same host; choose **Web Library**.
3. Add a title and an ordinary HTTPS address such as `https://example.com/`. Save the library and click **Launch on TV**.
4. On the TV, select **Web Library**, select a tile using the D-pad, and press OK. The TV receives the saved URL through its existing local launch API.
5. To exit an external website, press the physical Home button. Use Studio's Launch on TV or `python3 forge_core.py open` to return to Forge Home.

Bookmarks are stored in the private design, so Core preserves them across host service restarts. A one-session launcher retains changes only until it exits unless you export the design JSON and reuse it. Exported JSON includes URLs: review before sharing and avoid URLs containing private tokens. Importing an older design without a websites field clears the library.

## Configuration

Add a `websites` field to any valid design JSON:

```json
{
  "title": "YOUR TV",
  "websites": [
    {"id": "example", "label": "Example", "url": "https://example.com/"}
  ]
}
```

Up to 12 bookmarks, unique lowercase slug IDs, 1–24 character titles and up to 384 ASCII characters per URL. Use HTTPS with ordinary domain names, no embedded credentials or nonstandard ports. Unicode URLs can be percent-encoded or IDNA-encoded. Keep all personal designs in ignored files such as `design.local.json`.

## Compatibility and trust

- Only saved bookmark IDs are accepted as launch actions. The host does not fetch, resolve, rewrite, proxy or inspect external sites. Domain validation is syntactic, not a guarantee of public DNS, safe content or redirects.
- The TV loads the third-party page directly, independently of the Mac browser. Modern JavaScript, video formats, DRM, certificates, keyboard requirements and user-agent restrictions may prevent rendering or playback. Website controls are not under Forge's control.
- External sites are untrusted; choose reputable sites and content you are authorized to access. No streaming catalogs, download automation or bypasses are bundled.
- Preview simulates website launches and never opens them on a TV. Native streaming and HDMI shortcuts remain available from Forge Home.
- Experimental `--resume-session` clears its eligibility on website/native app/HDMI launches and Forge Remote Home actions; loading a Forge page again re-enables the page heartbeat. A physical Home press is still inferred through the TV API rather than intercepted.
- A public web launch is not a permanent launcher install. Forge Home and its control bridge still require the LAN host to be available.
- API acceptance is not proof of visible rendering, navigation or playback. VizioForge v0.5.0 has offline regression coverage; this feature needs real-TV validation.

Report compatibility with model, firmware, website type, visible rendering, remote navigation and playback outcome. Do not include private URLs, session paths, pairing credentials or unique device IDs.
