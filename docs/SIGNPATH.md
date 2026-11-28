# SignPath Foundation application notes

Project: **Endfield HUD**
Repository: https://github.com/T-Announcement/endfield-hud
License: Apache-2.0
Build system: GitHub Actions (`.github/workflows/build.yml`)

## Application facts

- Project name: Endfield HUD
- Repository URL: https://github.com/T-Announcement/endfield-hud
- Homepage URL: https://github.com/T-Announcement/endfield-hud
- Download URL: https://github.com/T-Announcement/endfield-hud/releases
- Privacy Policy URL: https://github.com/T-Announcement/endfield-hud/blob/main/PRIVACY.md
- Category: Developer tools / System utilities
- Tagline: A local secondary-display system monitor HUD with landscape and portrait layouts.
- Build System: GitHub Actions
- Maintainer Type: Individual
- Primary Discovery Channel: GitHub

## After acceptance

1. Install the SignPath GitHub App on `T-Announcement/endfield-hud`.
2. In SignPath, create:
   - project `endfield-hud`;
   - signing policy `release-signing`;
   - artifact configuration for the portable ZIP / PE file.
3. Add repository secrets:
   - `SIGNPATH_API_TOKEN`
4. Add a signing workflow that consumes `endfield-hud-unsigned` and submits a
   signing request with:
   - organization id;
   - project slug;
   - signing policy slug;
   - artifact configuration slug.
5. Download the signed artifact, verify with
   `Get-AuthenticodeSignature`, and publish it as a GitHub Release.

## Important

- SignPath Foundation certs are issued in SignPath Foundation's name, not the
  maintainer's personal name.
- Official ENDFIELD logo/style assets are fan assets and are excluded from the
  Apache-2.0 code license. See `NOTICE`.
- The project is a local utility; it does not upload telemetry. Weather requests
  send only the configured coordinates to Open-Meteo.
- Do not put PFX/private keys or signing tokens in the repository.
