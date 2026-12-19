# Forge Studio

Forge Studio is a visual editor for the TV launcher. It is served only to the computer hosting VizioForge, using the same randomized local session URL. It needs no account or external service.

## Start

Run `python3 launcher.py --preview` to try Studio without hardware, or run `python3 launcher.py --tv YOUR_TV_IP` to work on your own compatible television. Open the **Forge Studio** URL printed in Terminal.

## Design controls

- **Identity:** change the large home-screen title. The legacy message tile was removed.
- **Theme gallery:** choose one of six distinct animations; Matrix rain, Amber oscilloscope, Ice crystals, Violet aurora, Ember sparks and Mono geometric orbits.
- **App lineup:** remove a shortcut with ×, restore it from Available shortcuts with +, and reorder it. Web Library is a movable tile. The stock VIZIO Home shortcut is always kept.
- **Background:** upload a JPEG, PNG or WebP under 15 MB. Studio decodes and resizes it locally to fit within 1920×1920, converts it to JPEG (up to 360 KB), and strips original metadata via canvas. The private Core profile retains it; the TV receives it over the authorized LAN session. Adjust its 16:9 framing through drag, horizontal/vertical position and zoom. The source photo remains intact; remove it to restore animation.
- **Artwork:** explicitly contact VIZIO’s public catalog over HTTPS to retrieve available raster logos on the host, or upload your own permitted image. Core caches these privately; artwork is not exported.
- **Network:** open the TV-side LAN benchmark under Diagnostics and refresh the latest result.
- **Navigation:** opt in to Forge Return on Core; see [limitations](CORE.md#forge-return-experimental).
- **Apply to preview:** validate and store the design for the current session; the preview is the actual launcher rendered in a frame, with simulated actions.
- **Launch on TV:** apply the design and explicitly send the local launcher URL to the paired TV. In preview mode this button only simulates the launch.
- **Export design:** download JSON with your design and website bookmarks, without the private photo or automatic-return preference. Review your title and URLs before sharing. Pairing identity, credentials and LAN addresses are excluded.
- **Import JSON:** choose a previously saved design and apply it when ready.
- **Reset changes:** restore the most recently applied session design.

The interactive launcher does not write your design to disk automatically. With [Forge Core](CORE.md), applied designs are saved to the private Core profile and restored on restart. For the interactive launcher, save a local export if you want to reuse it with `--config`; photo uploads are omitted from exports and need to be reselected. Older designs with a message field are migrated; the message is discarded and Web Library is inserted if absent. Do not publish personal names, URLs, photos or screenshots in theme contributions.

## Preview safety

Studio's preview route uses a simulation-only action endpoint; remote keys, apps and HDMI actions in that preview never operate the actual TV. Forge Remote on the separate Remote tab sends real requests in a live TV session. The session indicator identifies whether you are previewing or connected.

If an update looks good, explicitly launch it. The original VIZIO Home and native streaming apps remain available.
