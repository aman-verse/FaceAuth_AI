# Windows VM camera timing

## Offline Windows V2 tile test

Verified on 19 December 2026 in FaceAuth-Independent. The local account
test passed from the FACEAUTH_USER DVD. The harness used the signed-in
guest user's SID with a mock user array and simulated face results.
Logon and unlock each returned no credential for both match and no match.
DLL activation and unload passed. The guest displayed an expired Windows
11 Enterprise Evaluation license notice during the run.

Run `lab/build_tile.ps1` to build and test the unregistered DLL. With
`pycdlib==1.14.0` on the Python path, run `python lab/user_disc.py` to
produce and verify `dist/FaceAuthUser.iso`. Mount it as a DVD in the lab VM.
In the guest, run `TestUser.cmd` from the FACEAUTH_USER disc as a local
test user. No installation or administrator rights are required.

The launcher passes the current local user SID to the child test process.
The harness supplies a mock Windows user array and checks that the tile
returns the selected SID through [GetUserSid](https://learn.microsoft.com/en-us/windows/win32/api/credentialprovider/nf-credentialprovider-icredentialprovidercredential2-getusersid).
It checks clearing on empty, ambiguous and missing arrays and a scenario
change. Only the offline singleton case is implemented. A passing result
does not establish Windows authentication or exercise LogonUI.

## Signed-out comparison verified on 17 December 2026

The V3 task started at 18:22:20 guest time and finished at 18:22:57.
It accepted 15 temporary samples, detected sign-out, reopened the virtual
HP webcam and reported a match (exit code 0). Task Scheduler confirmed
the same result and the completed FaceAuthVmCompareV3 task was deleted.

This run used a reference held in memory across sign-out. It did not test
the saved profile, lid wake, cold boot, spoof resistance or Windows unlock.

## Verified result on 17 December 2026

The Windows 11 VirtualBox guest ran FrameCheck2 at 17:46:45 guest time
after sign-out. Local Service received a nonempty sample from the
redirected HP HD Camera. The console appeared signed out on both checks.
Task Scheduler reported exit code 0 and no missed runs. No repeat is
scheduled. The test did not save an image or test face matching.

This result applies to a running guest after sign-out. Cold boot,
lid wake, locked sessions and the physical host remain untested.
There is no need to repeat the timing test for this guest configuration.

## Windows sign-in dependencies

The desktop vault derives its key from the app passphrase in
`src/faceauth/database/crypto.py`. The signed-out test has no such key.
A future unattended matcher needs separate, consented enrollment and
protected template access. Keep the existing vault encrypted.

The [Windows credential provider interface](https://learn.microsoft.com/en-us/windows/win32/secauthn/credential-providers-in-windows)
submits credentials for validation. Neither the camera task's exit code
nor a matching name is a Windows credential. The current project has no
Windows authentication mechanism for a face match. Keep the password
and PIN recovery options available. A photo can fool the RGB demo.

## Timing diagnostic

Run CameraTiming.exe after the first normal sign-in of a fresh VM boot.
Keep the camera attached throughout boot. The check compares the last
device arrival timestamp with the current session logon timestamp. A device
reconnection, VM restore or clock adjustment can change the result.
Unlocking an existing session does not give a new session start time.

The program lists both Camera and Image classes, which may include scanners.
Look for the virtual webcam. If timing is unavailable, the result is
inconclusive. Even an early arrival does not prove the driver can stream
on the secure desktop. This check does not request frames, install a
credential provider, read passwords or change Windows settings.

Build from the repository root in PowerShell with Zig 0.13.0 installed
under build/lab-tools using the ziglang Python wheel.

    .\build\lab-tools\ziglang\zig.exe cc -Os lab/CameraTiming.c -lsetupapi -lwtsapi32 -o build/CameraTiming.exe

Any command-line argument disables the pause for automated testing.
Exit code 0 means at least one device yielded both timestamps.

## One-time video check on the offline VirtualBox guest

Build FrameCheck.c using the same compiler with -Os -lmfplat -lmf
-lmfreadwrite -lmfuuid -lole32 -lwtsapi32. Replace CHECKSUM in
Schedule.cmd.in with the SHA256 of FrameCheck.exe and name it Schedule.cmd.
Place that file, FrameCheck.exe, Result.cmd and RemoveCheck.cmd on a
read-only virtual DVD. Keep it mounted until cleanup.

Run Schedule.cmd as administrator in the guest and confirm. It schedules
one execution four minutes later under Local Service with a 20 second
limit. Restart the guest immediately and wait until the displayed time
before signing in. Leave the VM running and keep the webcam attached.
Run Result.cmd as administrator to read the task result. Run RemoveCheck.cmd
as administrator to cancel or remove the task. Do not swap media before
cleanup. The task does not repeat.

The check requires session zero and exactly one video source named
VirtualBox Webcam - HP HD Camera. It checks Windows session information
before opening the source and after receiving a nonempty sample. No pixels
are copied into application storage. Session queries may fail under Local
Service. Codes 30 through 34 distinguish an active user, unexpected
state, missing console, access denial and other enumeration errors.
Run FrameCheck.exe --self-test for synthetic session tests without video.
Result.cmd rejects stale results from before the current boot. A successful read establishes access
in this service context only. It does not test lid wake, recognize a face
or provide a Windows credential.
## Temporary comparison across sign-out

Run Compare.cmd as administrator on the FACECOMPARE virtual DVD. Save work
first. This manual test uses Local Service without a recurring trigger.
Only the consenting participant should be visible. Look toward the camera
in even light, moving slightly until it turns off. The first scan collects
15 samples in process memory. The launcher waits for explicit readiness. Local Service writes sample counts,
phase messages and the return code in its local FaceAuth_AI/comparison-status.txt.
The next scan overwrites this file. CompareResult displays its timestamp even
after the task is deleted. No samples, names, or pictures go in the file.
Confirm sign-out only if capture finished. Stay facing the camera as it
reopens. Wait one minute before signing in normally. Run CompareResult.cmd
as administrator and confirm task removal. To cancel a running scan use
Task Scheduler to end FaceAuthVmCompareV3 and then remove that task.

The program uses a temporary reference, not the saved profile. It reports
a match only after five consecutive accepted frames while the console
appears signed out. It writes no pictures or templates to its own files.
Memory is subject to Windows paging and crash dumps. No liveness test
is performed. A photo may pass. Do not use this as a Windows credential.
No task should remain when the DVD is changed.

Build with build_compare.ps1 from the repository root. For a new lab DVD
replace CHECKSUM in Compare.cmd.in with the SHA-256 of FaceCompare3.exe
and bundle the resulting Compare.cmd alongside FaceCompare3.exe and
CompareResult.cmd. The packaged --self-test checks models and the native
session guard without opening the camera.

## Persistent VM profile experiment

Build lab/build_profile.ps1 from the repository root with the same local
toolchain. Package Profile.cmd.in as Profile.cmd after replacing CHECKSUM
with the FaceProfileLock.exe SHA-256. Both files go on the read-only lab DVD.

Run Profile.cmd as administrator in the offline guest. E saves 15 vectors
after consent. V starts a new manual process that waits for sign-out before
decrypting and comparing the reference. Sign back in normally after 75
seconds. R displays the result and removes the completed task. D deletes
only the lab template. There is no boot trigger. The service account's
local FaceAuth_AI folder contains vm-face-v1.dpapi and text status files.
Deleting the profile does not erase status files or VM snapshots.

This is a single VM reference without a Windows account binding. Other
processes running as Local Service can use the same DPAPI identity. No
Windows password, PIN or desktop vault key is requested. The comparison
is vulnerable to photos and cannot grant Windows access.


## One-shot lock comparison

Build with lab/build_profile.ps1. The paired Profile.cmd and
FaceProfileLock.exe are placed under dist/lab. Put both on a read-only
virtual DVD in an isolated Windows 11 guest without another camera logon
provider. Do not run the lock check alongside Rohos. A second provider
can occupy the camera or independently unlock the guest.

Run Profile.cmd as administrator and choose L, then confirm camera use.
Wait for Ready for lock. Lock the guest using its Start menu within 90
seconds. Once the scan finishes, use normal Windows sign-in and choose R
to read the outcome. The diagnostic has no recurring trigger or Windows
credential. Only a signed-in, unlocked console can arm it. The native
check uses WTSSessionInfoEx to check the console ID, logon timestamp
and lock flag. A missing or inaccessible session fails closed. A result
of zero means a match while the session was locked. It never grants
Windows access. A photograph may match.

On 18 December 2026 at 19:45:24 guest time, the FACELOCK3 run in
FaceAuth-Independent loaded the encrypted profile and matched while
locked (exit 0). The 19:37 run rejected all 600 frames for sharpness
(exit 45). The successful run used the same thresholds. Repeatability
and physical laptop wake remain unverified.

### Independent VM test environment

FaceAuth-Independent is a linked clone from the PreRohos-Preserved
snapshot. Keep the parent snapshot and its disk chain intact. This clone
uses a separate writable disk, has networking disabled, and mounts the
FACELOCK DVD with Profile.cmd and FaceProfileLock.exe. The original
FaceAuth-Win11 guest contains Rohos and should stay suspended during
this test. Connect the webcam to only one guest at a time.

Sign in to the independent guest normally, open the FACELOCK DVD and
run Profile.cmd as administrator. Choose L for the one-shot test. If
the profile cannot be decrypted, the test must stop before scanning.
Cloning does not guarantee the service's DPAPI keys are usable.

### Automatic checks during a VM test

On 18 December 2026, FACEWATCH1 in FaceAuth-Independent reported
`Scan 1 on lock`, loaded the encrypted profile, started the camera scan
and returned `Scan 1 result: 0`. The watcher remained active after the
match. This run verified the lock trigger only. It did not test wake
or unlock Windows.

Run Profile.cmd as administrator on FACEWATCH1. Choose W and confirm
while the guest is unlocked. Wait for "Watching for lock or locked resume".
Lock the guest and face the camera until the light turns off. Unlock
normally. Reopen Profile.cmd and choose R for progress. Each scan has
its own result code. Zero means a match. The final task code reflects
the last scan, or 43 if no event occurred. S stops the watch early.
Use R again after stopping to remove the task.

The watcher polls the same console session twice per second for ten
minutes. It starts at most three scans. A scan in progress may finish
after the window closes. A new lock or at least one second of detected
guest sleep ending in a locked session can start a scan. The sleep
estimate compares Windows tick count with unbiased interrupt time.
VirtualBox pause and host lid wake may be invisible to guest Windows.
There is no boot trigger, password handling or Windows unlock.

### Windows face status without a scan

From the project root on Windows, run
` .\.venv\Scripts\python.exe lab\windows_face_status.py `.
This prints the counts of color and infrared streams and the current
user's Windows face enrollment flag. It does not read the FaceAuth vault.
Exit 0 means the checks completed, including when no enrollment exists.
Exit 2 means a result is unavailable. Neither code indicates a Windows
sign-in.

### Offline Windows sign-in interface test

From the repository root, use the local Zig toolchain in PowerShell.

```powershell
$env:ZIG_GLOBAL_CACHE_DIR="$PWD\build\zig-cache"
.\build\lab-tools\ziglang\zig.exe cc -Wall -Werror -shared lab/TileProvider.c lab/TileProvider.def -lole32 -luuid -o build/FaceAuthTile.dll
if ($LASTEXITCODE) { throw 'DLL build failed' }
.\build\lab-tools\ziglang\zig.exe cc -Wall -Werror lab/TileContract.c -lole32 -luuid -o build/TileContract.exe
if ($LASTEXITCODE -eq 0) { .\build\TileContract.exe }
```

Keep assertions enabled. The test executable loads FaceAuthTile.dll
from its own directory, obtains the COM class factory and verifies
that the DLL can unload after release. It checks two read-only fields,
no default selection, no automatic logon and empty serialization for
both logon and unlock. The default test covers both positive and negative
synthetic results for each scenario. The optional `--watch-status` mode
reads the VM's last watcher line for display only. Neither mode registers
the DLL or verifies rendering in Windows LogonUI.
