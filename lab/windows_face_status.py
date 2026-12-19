"""Read-only Windows face capability checks. No frames, names, SIDs or templates in output."""

import json
import os
import subprocess
import sys
from pathlib import Path

# MediaFrameSourceGroup enumerates stream metadata without opening a capture session.
STREAMS = """
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$t = [Windows.Media.Capture.Frames.MediaFrameSourceGroup,Windows.Media.Capture,\
      ContentType=WindowsRuntime]
$groups = [System.Collections.Generic.IReadOnlyList`1].MakeGenericType($t)
$method = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and
    $_.GetGenericArguments().Count -eq 1 -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
} | Select-Object -First 1
$task = $method.MakeGenericMethod($groups).Invoke($null, @($t::FindAllAsync()))
if (!$task.Wait(10000)) { throw 'No response' }
$kinds = @(foreach ($group in $task.Result) {
    foreach ($info in $group.SourceInfos) { $info.SourceKind.ToString() }
})
ConvertTo-Json -InputObject $kinds -Compress
"""

# The WinBio query uses only the current user and returns a Boolean, never a template.
ENROLLMENT = r"""
$ErrorActionPreference='Stop'
Add-Type -TypeDefinition @'
using System;
using System.Security.Principal;
using System.Runtime.InteropServices;

public static class FaceAuthEnrollmentCheck {
    [DllImport("winbio.dll", ExactSpelling = true)]
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    static extern int WinBioGetEnrolledFactors([In] byte[] owner, out uint factors);

    public static bool CurrentUserHasFace() {
        using (var user = WindowsIdentity.GetCurrent()) {
            SecurityIdentifier sid = user.User;
            if (sid == null || sid.BinaryLength > 68) throw new InvalidOperationException();
            // WINBIO_IDENTITY, SID variant. Only inspect WINBIO_TYPE_FACIAL_FEATURES.
            byte[] owner = new byte[8+68];
            BitConverter.GetBytes(3u).CopyTo(owner, 0);
            BitConverter.GetBytes(sid.BinaryLength).CopyTo(owner, 4);
            sid.GetBinaryForm(owner, 8);
            uint factors;
            int hr = WinBioGetEnrolledFactors(owner, out factors);
            if (hr != 0) throw new InvalidOperationException("WinBio 0x" + hr.ToString("X8"));
            return (factors & 2u) != 0;
        }
    }
}
'@
[FaceAuthEnrollmentCheck]::CurrentUserHasFace() | ConvertTo-Json -Compress
"""


def query(command):
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    try:
        result = subprocess.run(
            [str(shell), "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True,
            check=True,
            timeout=20,
        )
        return json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def report(streams, enrolled):
    known = isinstance(streams, list) and all(isinstance(k, str) for k in streams)
    summary = {
        "color_streams": streams.count("Color") if known else None,
        "infrared_streams": streams.count("Infrared") if known else None,
        "windows_face_enrolled": enrolled if isinstance(enrolled, bool) else None,
    }
    # Even a visible IR stream and enrollment cannot prove successful sign-in.
    if None in summary.values():
        summary["finding"] = "Incomplete Windows checks. Unavailable values are unknown."
    elif not summary["infrared_streams"] and not enrolled:
        summary["finding"] = "No infrared stream or Windows face enrollment reported."
    elif not enrolled:
        summary["finding"] = "Windows reports no face enrollment for this account."
    else:
        summary["finding"] = "Windows reports face enrollment. Sign-in has not been tested."
    return summary


def main():
    if sys.platform != "win32":
        print("This check requires Windows.")
        return 2
    result = report(query(STREAMS), query(ENROLLMENT))
    print(json.dumps(result, indent=2))
    return 2 if None in result.values() else 0


if __name__ == "__main__":
    sys.exit(main())
