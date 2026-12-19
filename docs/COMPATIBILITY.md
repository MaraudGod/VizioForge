# Compatibility

Compatibility is determined by actual firmware and runtime behavior, not just the series name on the box. A connection or API success alone is not enough: look at the physical display.

## Initial hardware result

| Model | Model group | Firmware | API version | Result |
|---|---:|---|---|---|
| VIZIO V555-G4 | 185 | 2.600.596.0-10 | 3.0.12-2507.0002 | Prototype paired successfully, displayed a custom web page and home interface, and accepted physical remote navigation. |

The public VizioForge build generalizes that prototype and still needs end-to-end testing. Studio, Remote and the SDK were added in v0.2.0 and currently have offline tests. Manual Core launch and recovery were observed working on the V555-G4; automatic wake, reconnect and Resume remain experimental and require hardware testing; see [the standalone test matrix](STANDALONE.md). Use `--diagnose` or the Studio Diagnostics tab for a structured, privacy-filtered report. The source prototype's owner reported that it worked; individual streaming-app and input configurations were not systematically recorded. No other models are claimed as supported at this time.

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
