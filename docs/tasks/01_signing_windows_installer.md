# Task 01: Sign the Windows Installer

**Status:** Pending — requires a trusted code-signing certificate issued to Chetan
Maikhuri.

## Problem statement

When `installer\RepoDumper_Setup.exe` is run, Windows User Account Control (UAC)
shows **Publisher: Unknown**. The installer is currently unsigned. The `AppPublisher`
value in `installer.iss` is set to `Chetan Maikhuri`, but that value is installer
metadata and does not establish a trusted publisher identity for UAC.

## Goal

Sign the packaged application and final setup executable so Windows can verify their
integrity and display the certificate's publisher identity. The UAC prompt should
identify **Chetan Maikhuri** rather than an unknown publisher.

## Recommendation

Obtain a code-signing certificate from a certificate authority trusted by Windows.
The certificate must be issued to the identity that should appear as the publisher.
Use the CA's current instructions for enrollment, certificate storage, and timestamp
service.

Keep the private key protected, preferably in a hardware token or supported secure
certificate store. Do not commit a `.pfx`/`.p12` file, private key, or certificate
password to this public repository. Do not use a self-signed certificate to try to
remove the warning: other users' Windows systems will not trust it.

Signing may identify the publisher in UAC, but SmartScreen reputation warnings can
still appear for a newly signed or rarely downloaded release.

## Planned implementation steps

1. Obtain and install the trusted code-signing certificate on the release machine.
2. Record its certificate thumbprint locally; do not store the private key or its
   password in project files.
3. Use Microsoft's SignTool from the Windows SDK to sign `dist\RepoDumper.exe` with
   SHA-256 and the timestamp URL recommended by the certificate authority.
4. Compile `installer\RepoDumper_Setup.exe` with Inno Setup, then sign that final
   installer with the same certificate and timestamping policy. The final installer
   must be signed after Inno Setup creates it.
5. Update `build_windows.ps1` to optionally accept a certificate thumbprint, sign both
   executables at the correct points, and fail clearly if signing was requested but
   the certificate or SignTool is unavailable. The default local build can remain
   unsigned when no certificate is configured.
6. Document how to locate SignTool and configure the timestamp endpoint without
   exposing private credentials.

Example SignTool usage (replace placeholders with the certificate thumbprint and the
timestamp URL supplied by the certificate authority):

```powershell
signtool sign /fd SHA256 /tr <timestamp-url> /td SHA256 /sha1 <certificate-thumbprint> .\dist\RepoDumper.exe
signtool sign /fd SHA256 /tr <timestamp-url> /td SHA256 /sha1 <certificate-thumbprint> .\installer\RepoDumper_Setup.exe
```

Verify each signed file:

```powershell
signtool verify /pa /v .\dist\RepoDumper.exe
signtool verify /pa /v .\installer\RepoDumper_Setup.exe
Get-AuthenticodeSignature .\installer\RepoDumper_Setup.exe |
    Select-Object Status, SignerCertificate
```

For SignTool reference, see Microsoft's
[SignTool documentation](https://learn.microsoft.com/windows/win32/seccrypto/signtool).

## Acceptance criteria

- The final setup executable has a valid Authenticode signature and timestamp.
- The signature's verified subject identifies Chetan Maikhuri.
- UAC displays the verified publisher instead of **Unknown publisher** on a clean
  Windows test machine.
- The signed installer installs, launches, and uninstalls Repo Dumper successfully.
- No private signing credentials are stored in the repository or release artifact.

## Current limitation

The project does not currently have access to a trusted code-signing certificate for
Chetan Maikhuri. Until one is obtained and configured, rebuilding with
`build_windows.ps1` will create an unsigned installer and UAC will continue to show
**Unknown publisher**.
