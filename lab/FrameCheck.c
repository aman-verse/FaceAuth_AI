#define COBJMACROS
#include <windows.h>
#include <mfapi.h>
#include <mfidl.h>
#include <mfreadwrite.h>
#include <wtsapi32.h>

// Require a visible, connected console with no logged-on user.
static int check_sessions(const WTS_SESSION_INFO_1W *rows, DWORD n, DWORD console) {
    if (console == 0 || console == 0xffffffff) return 32;
    BOOL found = FALSE;
    for (DWORD i = 0; i < n; ++i) {
        const WTS_SESSION_INFO_1W *row = &rows[i];
        if (!row->SessionId || row->State == WTSListen) continue;
        if (row->State == WTSActive || (row->pUserName && *row->pUserName)) return 30;
        if (row->SessionId != console || row->State != WTSConnected) return 31;
        found = TRUE;
    }
    return found ? 0 : 32;
}

static int session_status(void) {
    WTS_SESSION_INFO_1W *rows = NULL;
    DWORD n = 0, level = 1;
    if (!WTSEnumerateSessionsExW(WTS_CURRENT_SERVER_HANDLE, &level, 0, &rows, &n))
        return GetLastError() == ERROR_ACCESS_DENIED ? 33 : 34;
    DWORD console = WTSGetActiveConsoleSessionId();
    int status = check_sessions(rows, n, console);
#ifdef FACE_LAB
    // Only the initial sampling phase accepts a single active console.
    if (status == 30) {
        status = 31;
        DWORD visible = 0;
        for (DWORD i = 0; i < n; ++i) {
            if (!rows[i].SessionId || rows[i].State == WTSListen) continue;
            visible++;
            if (rows[i].SessionId == console && rows[i].State == WTSActive) status = 30;
        }
        if (visible != 1) status = 31;
    }
#endif
    if (rows) WTSFreeMemoryExW(WTSTypeSessionInfoLevel1, rows, n);
    return status;
}

static int self_test(void) {
    WTS_SESSION_INFO_1W rows[3] = {0};
    rows[1].SessionId = 1;
    rows[1].State = WTSConnected;
    if (check_sessions(rows, 2, 1) || check_sessions(rows, 1, 1) != 32) return 1;
    rows[1].pUserName = L"Test";
    if (check_sessions(rows, 2, 1) != 30) return 2;
    rows[1].pUserName = NULL;
    rows[1].State = WTSActive;
    if (check_sessions(rows, 2, 1) != 30) return 3;
    rows[1].State = WTSConnected;
    rows[2].SessionId = 2;
    rows[2].State = WTSDisconnected;
    return check_sessions(rows, 3, 1) == 31 ? 0 : 4;
}

static int probe(BOOL inspect_only) {
    IMFAttributes *attrs = NULL;
    IMFActivate **devices = NULL;
    IMFMediaSource *source = NULL;
    IMFSourceReader *reader = NULL;
    UINT32 count = 0;
    int result = 21;
    if (FAILED(MFCreateAttributes(&attrs, 1))) goto done;
    if (FAILED(IMFAttributes_SetGUID(attrs, &MF_DEVSOURCE_ATTRIBUTE_SOURCE_TYPE,
                                    &MF_DEVSOURCE_ATTRIBUTE_SOURCE_TYPE_VIDCAP_GUID))) goto done;
    if (FAILED(MFEnumDeviceSources(attrs, &devices, &count))) goto done;
    result = 22;
    WCHAR name[256];
    if (count != 1 || FAILED(IMFActivate_GetString(devices[0],
        &MF_DEVSOURCE_ATTRIBUTE_FRIENDLY_NAME, name, 256, NULL)) ||
        wcscmp(name, L"VirtualBox Webcam - HP HD Camera")) goto done;
    result = session_status();
    if (inspect_only || result) goto done;
    result = 24;
    if (FAILED(IMFActivate_ActivateObject(devices[0], &IID_IMFMediaSource, (void**)&source))) goto done;
    if (FAILED(MFCreateSourceReaderFromMediaSource(source, NULL, &reader))) goto done;
    result = 25;
    for (int i = 0; i < 4; ++i) {
        DWORD flags = 0, length = 0;
        IMFSample *sample = NULL;
        HRESULT hr = IMFSourceReader_ReadSample(reader, MF_SOURCE_READER_FIRST_VIDEO_STREAM,
                                                0, NULL, &flags, NULL, &sample);
        if (sample) {
            if (SUCCEEDED(hr) && !(flags & MF_SOURCE_READERF_ERROR) &&
                SUCCEEDED(IMFSample_GetTotalLength(sample, &length)) && length)
                result = session_status();
            IMFSample_Release(sample);
            break;
        }
        if (FAILED(hr) || (flags & (MF_SOURCE_READERF_ERROR | MF_SOURCE_READERF_ENDOFSTREAM))) break;
    }
done:
    if (reader) IMFSourceReader_Release(reader);
    if (source) { IMFMediaSource_Shutdown(source); IMFMediaSource_Release(source); }
    for (UINT32 i = 0; i < count; ++i) IMFActivate_Release(devices[i]);
    CoTaskMemFree(devices);
    if (attrs) IMFAttributes_Release(attrs);
    return result;
}

#ifdef FACE_LAB
// Bind a one-shot lock check to the same interactive logon across the scan.
__declspec(dllexport) int lab_lock_state(DWORD *console, LONGLONG *logon) {
    DWORD session = 1, bytes = 0;
    LPWSTR raw = NULL;
    if (!ProcessIdToSessionId(GetCurrentProcessId(), &session) || session != 0) return 20;
    DWORD id = WTSGetActiveConsoleSessionId();
    if (id == 0 || id == 0xffffffff || (*console && id != *console)) return 32;
    if (!WTSQuerySessionInformationW(WTS_CURRENT_SERVER_HANDLE, id, WTSSessionInfoEx,
                                     &raw, &bytes)) return 33;
    int result = 34;
    WTSINFOEXW *info = (WTSINFOEXW *)raw;
    if (info && bytes >= sizeof(*info) && info->Level == 1) {
        WTSINFOEX_LEVEL1_W *row = &info->Data.WTSInfoExLevel1;
        LONGLONG stamp = row->LogonTime.QuadPart;
        if (row->SessionId == id && row->SessionState == WTSActive && stamp > 0 &&
            (!*logon || *logon == stamp)) {
            if (row->SessionFlags == WTS_SESSIONSTATE_UNLOCK) result = 30;
            if (row->SessionFlags == WTS_SESSIONSTATE_LOCK) result = 35;
            *console = id;
            *logon = stamp;
        }
    }
    if (raw) WTSFreeMemory(raw);
    return result;
}

__declspec(dllexport) int lab_status(BOOL camera) {
    DWORD session = 1;
    if (!ProcessIdToSessionId(GetCurrentProcessId(), &session) || session != 0) return 20;
    if (!camera) return session_status();
    if (FAILED(CoInitializeEx(NULL, COINIT_MULTITHREADED))) return 21;
    int result = 21;
    if (SUCCEEDED(MFStartup(MF_VERSION, MFSTARTUP_FULL))) {
        result = probe(TRUE);
        MFShutdown();
    }
    CoUninitialize();
    return result;
}
#else
int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "--self-test")) return self_test();
    DWORD session = 1;
    if (argc != 2 || strcmp(argv[1], "--vm-check") ||
        !ProcessIdToSessionId(GetCurrentProcessId(), &session) || session != 0) return 20;
    if (FAILED(CoInitializeEx(NULL, COINIT_MULTITHREADED))) return 21;
    if (FAILED(MFStartup(MF_VERSION, MFSTARTUP_FULL))) { CoUninitialize(); return 21; }
    int result = probe(FALSE);
    MFShutdown();
    CoUninitialize();
    return result;
}

#endif
