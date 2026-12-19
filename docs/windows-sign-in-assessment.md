# Windows sign-in feasibility

**Decision on 19 December 2026. Automatic Windows unlock is blocked.**
The target is an offline, face-only unlock with the built-in HP HD Camera
on Windows 11 Home Single Language, using the existing personal Microsoft
account. The watcher recognizes an enrolled face on a locked wake. The
session remained locked after the match. No Windows sign-in component
is installed by this project.

The [technical question](windows-auth-question.md) was published on
[Microsoft Q&A as question 6108400](https://learn.microsoft.com/en-us/answers/questions/6108400/does-windows-support-offline-unlock-of-a-personal)
on 19 December 2026 under Windows development | Windows API - Win32.
It asks how Windows can validate an offline unlock for a personal Microsoft
account without storing or resubmitting the Windows password or PIN.

## What the laptop and prototype actually report

| Check | Observation | Implication |
| --- | --- | --- |
| Windows camera source metadata | One color stream, zero infrared streams | Windows exposes no IR stream for the native face sensor requirement. |
| Current user's Windows Biometric Framework enrollment | No face factor reported | FaceAuth enrollment and Windows enrollment are separate. |
| Device inventory including non-present cameras | Only HP HD Camera reported | No second disabled camera was identified. |
| HP wake at 15:32:47 on 19 December | The watcher loaded its Windows-protected copy, matched and rearmed by 15:32:52. Both session readings were locked. | This verified a match without an app passphrase, after a previous failed scan. It did not grant access. |
| Offline DLL, both logon and unlock scenarios | Match and no-match cases all returned an empty credential. Automatic submission was false. | A successful DLL test establishes display behavior only. |

The read-only check in [windows_face_status.py](../lab/windows_face_status.py)
uses [media stream enumeration](https://learn.microsoft.com/en-us/uwp/api/windows.media.capture.frames.mediaframesourcegroup.findallasync)
and [WinBioGetEnrolledFactors](https://learn.microsoft.com/en-us/windows/win32/api/winbio/nf-winbio-winbiogetenrolledfactors).
It never opens the camera or retrieves a face template. Its output omits
account identifiers. A failed query yields an unknown result. Stream
visibility alone cannot certify hardware compatibility.

## What blocks a Windows unlock

The missing piece is a Windows authentication method for this account.
The [watcher](../scripts/lid_wake.py) runs in an existing signed-in
session. The [test provider](../lab/TileProvider.c) uses a match only
for its label. Its serialization function explicitly returns
`CPGSR_NO_CREDENTIAL_NOT_FINISHED`. In the [Windows sign-in contract](https://learn.microsoft.com/en-us/windows/win32/api/credentialprovider/nf-credentialprovider-icredentialprovidercredential-getserialization),
the provider must supply a credential that the Windows authentication
system can validate. Registering the current DLL would not supply one.

| Candidate | Finding for this setup |
| --- | --- |
| [Windows Hello Face](https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/windows-hello-face-authentication) | Requires a near-infrared camera. The HP color stream serves the app matcher only. |
| [WinBioLogonIdentifiedUser](https://learn.microsoft.com/en-us/windows/win32/api/winbio/nf-winbio-winbiologonidentifieduser) | Performs fast user switching after a Windows biometric session identifies a user. It cannot consume an SFace score or a match flag. |
| [WinBioSetCredential](https://learn.microsoft.com/en-us/windows/win32/api/winbio/nf-winbio-winbiosetcredential) | The documented credential type is a password. It does not register a custom face matcher with Windows. |
| [Trusted signal unlock](https://learn.microsoft.com/en-us/windows/security/identity-protection/hello-for-business/trusted-signal-unlock) | Supplements a Windows Hello for Business first factor. It does not turn a custom camera signal into one. |
| [Rohos Face Logon](https://rohos.com/products/rohos-face-logon/) | The vendor documents automatic login using its own recognition. The VM test established that behavior for Rohos. No documented interface was found for supplying our matcher as the authenticator. |
| [OpenOTP for Windows](https://docs.rcdevs.com/openotp-ap/) | The documented passwordless local-account flows use OpenOTP's supported methods. They do not document accepting an offline FaceAuth result for a personal Microsoft account. |
| [Custom LSA package](https://learn.microsoft.com/en-us/windows/win32/secauthn/lsa-authentication-model) | Windows allows custom protocols. The documentation does not establish authorization for this personal Microsoft account based on a third-party RGB match. A local lab identity would be a different test. |

### Why a custom package cannot simply be installed

Microsoft distinguishes a credential provider from an authentication
package. When [added LSA protection](https://learn.microsoft.com/en-us/windows-server/security/credentials-protection-and-management/configuring-additional-lsa-protection)
is active, an LSA plug-in must carry a Microsoft signature. The
[submission requirements](https://learn.microsoft.com/en-us/windows-hardware/drivers/dashboard/file-signing-reqs)
include organization-level EV signing. This requirement concerns protected
LSA plug-ins, not the offline test DLL. The available boot log did not
confirm the protection state on this specific machine. Signing also
does not establish account compatibility or prove a face is live.

The watcher has no presentation attack defense. A recent diagnostic file
or a similarity score cannot attest to a live person. The
[Windows Hello biometric requirements](https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/windows-hello-biometric-requirements)
include presentation attack defenses for facial recognition. The project
has no measured attack-resistance or false-acceptance guarantees.

**Acceptance criterion.** A supported method must authenticate the actual
target account, leave recovery sign-in available and reject stale, replayed
or invalid inputs. A test must establish that Windows unlocked through that
method without manual input. A change in lock state during a scan could
be a PIN entry and is discarded. Cold boot must be tested separately.

## Findings

- The development laptop reports Windows 11 Home Single Language, virtualization enabled and 15.3 GiB usable RAM. Windows reports an active hypervisor. The [Hyper-V role](https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/get-started/Install-Hyper-V) is unavailable on Home.
- The desktop vault requires the app passphrase. The optional lid watcher can read a separate current-user protected template after sign-in. It has no Windows login secret.
- A successful match authorizes only the demo dashboard. A [Windows credential provider](https://learn.microsoft.com/en-us/windows/win32/secauthn/credential-providers-in-windows) collects credentials. Windows authentication components decide whether to accept them. No Windows-recognized credential is produced by this app.
- The existing evaluation covers synthetic timing and logic. Real-person error rates and presentation attack resistance remain unknown.

## Isolated test plan

Use a separate Windows guest, a test account and a clean checkpoint. Keep the host sign-in settings and native guest recovery option intact. Do not copy real profiles or credentials into the guest.

1. Verify guest access to the built-in webcam during an explicit, visible camera test. Verify release and reopening. A virtual camera test cannot establish physical lid-wake behavior.
2. Test fresh startup and resume separately. Record whether the camera and encrypted profiles are available at each stage. Treat camera errors, missing keys, expired challenges and unknown identities as denials.
3. Before any sign-in integration, identify a supported Windows authentication path for the target account and a secure way to access templates. Stop if either is missing. Never store or replay a Windows PIN or password.
4. Confirm that shutting down FaceAuth or losing a camera cannot prevent normal Windows sign-in. Keep the experiment isolated until recovery and independent biometric evaluation are complete.

## VirtualBox lab

The FaceAuth-Win11 VM uses two virtual CPUs, 4096 MiB RAM, an 80 GiB dynamically allocated virtual disk, EFI Secure Boot and virtual TPM 2.0. The network cable, audio, clipboard and drag-and-drop start disconnected or disabled. A second read-only virtual DVD maps just a copy of the Windows release ZIP. No personal profiles, host credentials or host camera are attached.

For Windows error 1455, check Task Manager → Performance → Memory → Committed. The difference between the two numbers must accommodate the guest and VirtualBox overhead. Save your work and close unused applications before retrying. The host has a manually managed paging file. No paging or boot settings were changed.

Use the [Microsoft Windows 11 Enterprise evaluation ISO](https://www.microsoft.com/en-us/evalcenter/download-windows-11-enterprise) in the first virtual optical drive. Start the VM through VirtualBox Manager and use only the guest's empty virtual disk for setup. Review the license in the VM and use a separate test identity. After installation, eject the Windows ISO and take a clean snapshot. Extract FaceAuth.zip from the FACEAUTH virtual DVD into the guest before launching FaceAuth.exe.

The guest verified camera access and a saved-profile match after sign-out. The separate physical laptop tests below cover lid wake.


## December 2026 test attribution

FaceAuth loaded the encrypted VM reference after sign-out and reported
a match. A separate Rohos trial performed the observed Windows unlock.
On 18 December 2026 the [manual lock test](../lab/README.md) returned
exit code 0 in FaceAuth-Independent without Rohos. FaceAuth matched
the enrolled face while the guest was locked. Windows remained locked.
The first test required manual activation. Later that day, the opt-in
FACEWATCH1 watcher automatically started a scan on VM lock and matched
the enrolled face (scan 1, result 0). Neither test exercised lid wake.
Do not use a diagnostic match to release a stored password.

[Windows Hello Face](https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/windows-hello-face-authentication)
requires a near-infrared camera. The HP HD Camera exposed in this lab
is an RGB webcam. There is no native FaceAuth credential to submit.

### Windows 11 DLL test, 18 December 2026

In FaceAuth-Independent, the FACETILE1 DVD's TileContract.exe loaded
FaceAuthTile.dll and called its COM factory directly. Both usage
scenarios passed the read-only field checks. The test verified that
the provider declined text input, returned no credential and unloaded.
The terminal's “Unlock passed” refers to those interface checks.
Windows LogonUI did not run this test. The DLL has no link to the
watcher's result and registering it alone would not enable sign-in.

### FACETILE2 result display, 18 December 2026

In FaceAuth-Independent, scan 1 returned 45 with no detected face in
474 frames. Scan 2 returned 0 while locked. After manual sign-in,
`TileContract.exe --watch-status` displayed the recent match for both
test scenarios. This version reads the watcher's diagnostic output
for display only. File timestamps do not authenticate a result.
The test ran outside LogonUI and did not unlock Windows.

The same result expired after the two-minute display window while the
watcher was still running. Stopping the test produced scheduler status
267014. This is separate from scan 2's successful face comparison.

### Lid wake evidence

The independent guest reports no S0 low-power idle, S3 or hibernation.
On the HP host, lid close is set to sleep on AC and battery. Windows
logged Modern Standby exits with reason Lid on December 17 and 18,
2026. The host can distinguish lid wakes from keyboard and touchpad
wakes. These events do not establish session lock state, camera access
or authentication. No host wake trigger was installed.

### Physical laptop test on 18 December 2026

Windows logged lid sleep at 20:52:47 and lid wake at 20:53:32 local
time. The one-shot listener in scripts/lid_wake.py detected the wake,
opened the camera and reported three consecutive usable face frames.
The listener then exited. No startup task was installed. This test
did not establish whether capture preceded PIN entry, compare an
identity or unlock Windows.

### Enrolled profile test on 18 December 2026

The HP laptop entered standby at 20:59:16 and woke from a lid event at
20:59:39. The one-shot VerifyLid.cmd comparison returned 0 at 20:59:42
after five consecutive matches against the active desktop profile.
The test required the app passphrase before sleep. It did not record
the timing of Windows sign-in or grant desktop access. It ended after
one wake and did not install a startup trigger.

### Optional desktop watcher

The separate FaceAuth Lid Watch shortcut runs scripts/WatchLid.cmd
after user sign-in. It uses the optional protected template if configured.
Otherwise it requests the app passphrase locally. The watcher keeps one enrolled
profile in memory and checks it on each qualifying HP lid wake.
The camera closes between attempts. Closing the window ends the watch.
Run scripts/DisableLidStartup.cmd to remove the shortcut before moving
the project. The existing dashboard shortcut is separate.

This desktop process cannot start at the first Windows sign-in screen,
perform liveness verification, or unlock Windows. A photo could match.

On 18 December 2026 at 21:16:19 the laptop resumed on a lid event.
Windows reported unlocked immediately before and after capture. The
profile matched and the listener restarted at 21:16:21. This run does
not establish a match while locked. For a controlled repeat, explicitly
lock Windows with Win+L before closing the lid.

In the controlled repeat on 18 December 2026, the HP laptop entered
standby at 21:19:01 and woke on lid open at 21:19:17. Windows reported
locked both before and after capture. FaceAuth matched the enrolled
profile and resumed listening by 21:19:20. Windows stayed locked.
This verifies recognition during a locked wake in an existing user
session. It does not establish cold-boot recognition or automatic sign-in.

### Personal Microsoft account compatibility

The target uses a personal Microsoft account on a PC outside Microsoft
Entra and Active Directory. Microsoft's [FIDO2 Windows sign-in deployment](https://learn.microsoft.com/en-us/entra/identity/authentication/howto-authentication-passwordless-security-key-windows)
requires Entra join or hybrid join and a compatible key. The
[companion device framework](https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/windows-hello-companion-device-framework)
is deprecated. Neither route converts an RGB comparison into a Windows
Hello face credential. Keep the tile offline until a supported credential
for this account can be demonstrated independently of camera matching.

### Built-in HP camera research

The target remains the existing personal account and HP HD Camera.
Microsoft documents [passkey plugins](https://learn.microsoft.com/en-us/windows/security/identity-protection/passkeys/)
for websites and apps. No desktop unlock exchange for a third-party
RGB match was identified. The [WinBio enumeration API](https://learn.microsoft.com/en-us/windows/win32/api/winbio/nf-winbio-winbioenumbiometricunits)
documents fingerprint support only. It cannot establish that Windows
accepts this webcam as a face authenticator.

Before expanding the tile, require a documented method for Windows to
validate a credential for the existing account. Test that method in the
isolated VM with the camera disconnected. A successful test must change
the Windows session from locked to unlocked through Windows authentication.
A watcher message or tile label is insufficient evidence.

The [Windows authentication package interface](https://learn.microsoft.com/en-us/windows/win32/secauthn/authentication-packages)
supports implementing authentication protocols. Its documentation does
not establish a way to exchange a third-party face match for a personal
Microsoft account credential. [Web sign-in](https://learn.microsoft.com/en-us/windows/security/identity-protection/web-sign-in/)
also requires an eligible organizational device. No supported exchange
was identified for this configuration. A compatible Windows Hello IR
camera would enable a separate Windows-managed enrollment.
