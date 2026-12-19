# Forge Studio

Forge Studio is a visual editor for the TV launcher. It is served only to the computer hosting VizioForge, using the same randomized local session URL. It needs no account or external service.

## Start

Run `python3 launcher.py --preview` to try Studio without hardware, or run `python3 launcher.py --tv YOUR_TV_IP` to work on your own compatible television. Open the **Forge Studio** URL printed in Terminal.

## Design controls

- **Identity:** edit the large home-screen title, the top header label and the subtitle independently. Leave the top label blank to use the title followed by / LOCAL TV; clear the subtitle to hide it.
- **Theme gallery:** choose one of six distinct animations; Matrix rain, Amber oscilloscope, Ice crystals, Violet aurora, Ember sparks and Mono geometric orbits.
- **App lineup:** toggle any shortcut or remove it with ×, restore it from Add more shortcuts with +, and reorder it. Choose among native apps, Web Library, saved website bookmarks and supported TV tools. Up to 24 tiles. Use Box size to select 3–9 columns; larger boxes wrap into further rows with spacing, and remote focus scrolls them into view. A small stock Home escape remains if its tile is hidden.
- **Quick access:** independently toggle, add, reorder and resize up to 16 tiles (1–7 columns). Add HDMI inputs, Network, volume +/−, mute, channel +/−, input menu, native apps or bookmarks. Remote commands are firmware-dependent.
- **Background:** add up to six JPEG, PNG or WebP photos under 15 MB each. Studio decodes and resizes it locally to fit within 1920×1920, converts it to JPEG (up to 360 KB), and strips original metadata via canvas. The private Core profile retains the resized photos; the TV receives them over the authorized LAN session. Select a thumbnail to adjust its individual 16:9 crop through drag, horizontal/vertical position and zoom. Enable gentle zoom for subtle motion and select a 5–120 second interval. Remove all photos to restore theme animation. The originals remain intact.
- **Artwork:** explicitly contact VIZIO’s public catalog over HTTPS to retrieve available raster logos on the host, or upload your own permitted image. Core caches these privately; artwork is not exported.
- **Forge Cast:** choose a saved page, open its own browser window, use macOS AirPlay window sharing, or play a private MP4/MP3 via the Studio media player. See [Forge Cast](CAST.md).
- **Network:** open the TV-side LAN benchmark under Diagnostics and refresh the latest result.
- **Navigation:** opt in to Forge Return on Core; see [limitations](CORE.md#forge-return-experimental).
- **Apply to preview:** validate and store the design for the current session; the preview is the actual launcher rendered in a frame, with simulated actions.
- **Launch on TV:** apply the design and explicitly send the local launcher URL to the paired TV. In preview mode this button only simulates the launch.
- **Export design:** download JSON with your design and website bookmarks, without the private photos or automatic-return preference. Review your title, header, subtitle and URLs before sharing. Pairing identity, credentials and LAN addresses are excluded.
- **Import JSON:** choose a previously saved design and apply it when ready.
- **Reset changes:** restore the most recently applied session design.

The interactive launcher does not write your design to disk automatically. With [Forge Core](CORE.md), applied designs are saved to the private Core profile and restored on restart. For the interactive launcher, save a local export if you want to reuse it with `--config`; photo uploads are omitted from exports and need to be reselected. Older designs with a message field are migrated; the message is discarded and Web Library is inserted if absent. Do not publish personal names, URLs, photos or screenshots in theme contributions.

## Preview safety

Studio's preview route uses a simulation-only action endpoint; remote keys, apps and HDMI actions in that preview never operate the actual TV. Forge Remote on the separate Remote tab sends real requests in a live TV session. The session indicator identifies whether you are previewing or connected.

If an update looks good, explicitly launch it. The original VIZIO Home and native streaming apps remain available.
