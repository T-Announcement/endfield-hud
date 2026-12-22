# Release signing status

The 2.0.0 public installer and application are unsigned. The project makes no
claim of certification or approval by SignPath. Private testing certificates
are excluded from the build and from Git. Microsoft components retain their
own publisher signatures.

The release includes SHA256SUMS.txt to check the integrity of the installer
and portable ZIP. The build validates the pinned WebView2 NuGet package hash
and the Microsoft signatures of the loader and bootstrapper before packaging.
See [the release page](https://github.com/T-Announcement/endfield-hud/releases/latest)
for the published files.
