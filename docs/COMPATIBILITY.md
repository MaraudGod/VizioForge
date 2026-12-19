# Compatibility

Compatibility is determined by actual firmware and runtime behavior, not just the series name on the box. A connection or API success alone is not enough: look at the physical display.

## Initial hardware result

| Model | Model group | Firmware | API version | Result |
|---|---:|---|---|---|
| VIZIO V555-G4 | 185 | 2.600.596.0-10 | 3.0.12-2507.0002 | Prototype paired successfully, displayed a custom web page and home interface, and accepted physical remote navigation. |

The public VizioForge build generalizes that prototype and still needs end-to-end testing. Studio, Remote and the SDK were added in v0.2.0 and currently have offline tests. Manual Core launch and recovery were observed working on the V555-G4, along with one successful Forge Resume power cycle. Automatic restoration remains opt-in and experimental; confirmed-standby and reconnect-only modes, unknown-app recovery, repeatability and other models still require hardware testing; see [the standalone test matrix](STANDALONE.md). Use `--diagnose` or the Studio Diagnostics tab for a structured, privacy-filtered report. The source prototype's owner reported that it worked; individual streaming-app and input configurations were not systematically recorded. No other models are claimed as supported at this time.

## First automatic Forge Resume result

**Owner-confirmed on December 18, 2026** — V555-G4, model group 185, firmware 2.600.596.0-10, VizioForge v0.4.0.

| Test | Observed result |
|---|---|
| Core LAN-hosted launcher | Visible launch |
| Manual recovery after blank screen | Visible launch |
| Resume from the prior Forge session after off/on | Visible automatic relaunch; approximately five seconds after power-on, owner estimate |
| Session detection | Private TV page presence observed before shutdown and again after relaunch |
| Resume safety branch | Sustained API outage, then unknown app followed by confirmed stock Home; launch used the stock-Home branch |

Sanitized observation (no device or network identifiers):

```text
own launcher session observed; monitoring
observed transitional power state
API unavailable after own session; measuring outage
session outage confirmed; waiting for power on
resume candidate: unknown (1/3)
resume candidate: stock-home (1/2)
Resume launch requested; verify on the TV.
own launcher session observed; monitoring
```

The owner reported seeing VizioForge again without a manual launch after powering the TV on. The LAN host remained running. This is **one successful owner-observed trial**, not a benchmark, a proof of universal compatibility, a test of native-app/HDMI preservation, or a standalone firmware install. The unknown-app recovery branch did not actually trigger the launch in this trial. Further repeated tests and a negative-control trial from stock Home are encouraged.

## Owner follow-up

The same V555-G4 owner reported v0.8.0 interactive design features working and confirmed Mac screen mirroring. Specific-window mirroring, AirPlay media playback from Studio, Google Cast, and TV Player in v0.9.0 remain unconfirmed on physical hardware.

## Report a result

1. Run `python3 launcher.py --tv YOUR_TV_IP --inspect`.
2. Review the field-allowlisted output.
3. Run the launcher and record each result independently:
   - API reachable
   - PIN appeared
   - Pairing succeeded
   - Conjure page visibly opened
   - remote arrows and OK worked
   - each tested native app actually opened
   - HDMI input actually switched
   - physical Home returned to stock VIZIO Home
4. Open a hardware compatibility issue with the sanitized report and results.

Never include private IP/MAC addresses, serials, app tokens, pairing PINs, session URLs, cast names, user account data, screenshots with family details, or full raw API responses.

## Scope

This project targets compatible VIZIO SmartCast televisions, not all VIZIO products or every generation marketed under VIZIO Home. The two potential API ports are 7345 and 9000. Developer-debugger ports are not necessary for the normal launcher workflow. No firmware downgrade, patch, exploit or privilege escalation is required or supported.
