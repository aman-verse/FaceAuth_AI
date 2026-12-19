#include "TileLab.h"
#ifdef NDEBUG
#error The contract test requires assertions
#endif

typedef HRESULT (WINAPI *GetFactory)(REFCLSID, REFIID, void **);
typedef HRESULT (WINAPI *UnloadCheck)(void);

typedef BOOL (WINAPI *DisplayResult)(const char *, DWORD, LONG64);

static LONG64 ticks(FILETIME time) {
    return ((LONG64)time.dwHighDateTime << 32) | time.dwLowDateTime;
}

static BOOL read_watcher(DisplayResult display) {
    WCHAR path[MAX_PATH];
    UINT len = GetWindowsDirectoryW(path, MAX_PATH);
    if (!len || len >= MAX_PATH || wcscat_s(path, MAX_PATH,
        L"\\ServiceProfiles\\LocalService\\AppData\\Local\\FaceAuth_AI\\watch-status.txt")) return FALSE;
    HANDLE file = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING,
                              FILE_FLAG_OPEN_REPARSE_POINT, NULL);
    if (file == INVALID_HANDLE_VALUE) {
        wprintf(L"Watcher status unavailable (Windows error %lu).\n", GetLastError());
        return FALSE;
    }
    BY_HANDLE_FILE_INFORMATION info;
    char data[8192];
    DWORD size = 0;
    BOOL ok = GetFileInformationByHandle(file, &info)
        && !(info.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT)
        && !info.nFileSizeHigh && info.nFileSizeLow <= sizeof(data)
        && ReadFile(file, data, sizeof(data), &size, NULL) && size == info.nFileSizeLow;
    CloseHandle(file);
    if (!ok || !size || data[size-1] != '\n') return FALSE;
    size--;
    if (size && data[size-1] == '\r') size--;
    DWORD start = size;
    while (start && data[start-1] != '\n') start--;
    return display(data + start, size - start, ticks(info.ftLastWriteTime));
}

static void check_tile(Provider *p, BOOL unlock, BOOL matched, BOOL live) {
    DWORD n, index;
    BOOL automatic = TRUE;
    Tile *t;
    assert(p->lpVtbl->GetCredentialCount(p, &n, &index, &automatic) == S_OK);
    assert(n == 1 && index == (DWORD)-1 && !automatic);
    assert(p->lpVtbl->GetCredentialAt(p, 1, &t) == E_INVALIDARG && !t);
    assert(p->lpVtbl->GetCredentialAt(p, 0, &t) == S_OK);
    automatic = TRUE;
    assert(t->lpVtbl->SetSelected(t, &automatic) == S_OK && !automatic);
    assert(t->lpVtbl->SetStringValue(t, 0, L"test") == E_NOTIMPL);
    assert(p->lpVtbl->GetFieldDescriptorCount(p, &n) == S_OK && n == 2);
    for (DWORD i = 0; i < n; i++) {
        Field *f;
        LPWSTR s;
        assert(p->lpVtbl->GetFieldDescriptorAt(p, i, &f) == S_OK);
        assert(f->cpft == (i ? CPFT_SMALL_TEXT : CPFT_LARGE_TEXT));
        CREDENTIAL_PROVIDER_FIELD_STATE state;
        CREDENTIAL_PROVIDER_FIELD_INTERACTIVE_STATE action;
        assert(t->lpVtbl->GetFieldState(t, i, &state, &action) == S_OK);
        assert(action == CPFIS_NONE);
        assert(state == (i ? CPFS_DISPLAY_IN_SELECTED_TILE : CPFS_DISPLAY_IN_BOTH));
        assert(t->lpVtbl->GetStringValue(t, i, &s) == S_OK);
        if (i && !live) assert((wcsstr(s, L"recent match") != NULL) == matched);
        wprintf(L"%ls\n", s);
        CoTaskMemFree(s);
        CoTaskMemFree(f->pszLabel);
        CoTaskMemFree(f);
    }
    Serialization data;
    memset(&data, 0xff, sizeof(data));
    CREDENTIAL_PROVIDER_GET_SERIALIZATION_RESPONSE response;
    assert(t->lpVtbl->GetSerialization(t, &response, &data, NULL, NULL) == S_OK);
    assert(response == CPGSR_NO_CREDENTIAL_NOT_FINISHED && !data.rgbSerialization && !data.cbSerialization);
    t->lpVtbl->Release(t);
    wprintf(L"%ls interface (%ls) returned no Windows credential.\n",
            unlock ? L"Unlock" : L"Logon", matched ? L"match" : L"no match");
}

// Synthetic users exercise the Windows V2 interfaces without reading host accounts.
static DWORD user_count;
static ULONG held;
static WCHAR sample[192] = L"S-1-5-21-101-202-303-1001";
static HRESULT WINAPI mock_sid(ICredentialProviderUser *user, LPWSTR *out) {
    *out = CoTaskMemAlloc(sizeof(sample));
    if (!*out) return E_OUTOFMEMORY;
    memcpy(*out, sample, sizeof(sample));
    return S_OK;
}
static ULONG WINAPI drop_user(ICredentialProviderUser *u) { assert(held); return --held; }
static HRESULT WINAPI mock_count(ICredentialProviderUserArray *a, DWORD *out) {
    *out = user_count;
    return S_OK;
}
static HRESULT WINAPI mock_at(ICredentialProviderUserArray *a, DWORD i, ICredentialProviderUser **out) {
    static ICredentialProviderUserVtbl methods = {.GetSid = mock_sid, .Release = drop_user};
    static ICredentialProviderUser user = {&methods};
    assert(user_count == 1 && !i);
    held++;
    *out = &user;
    return S_OK;
}
static void check_users(Provider *p) {
    ICredentialProviderUserArrayVtbl methods = {.GetCount = mock_count, .GetAt = mock_at};
    ICredentialProviderUserArray users = {&methods};
    ICredentialProviderSetUserArray *sink = NULL;
    assert(p->lpVtbl->QueryInterface(p, &IID_ICredentialProviderSetUserArray, (void **)&sink) == S_OK);
    Tile *base = NULL;
    assert(p->lpVtbl->GetCredentialAt(p, 0, &base) == S_OK);
    ICredentialProviderCredential2 *v2 = NULL;
    assert(base->lpVtbl->QueryInterface(base, &IID_ICredentialProviderCredential2, (void **)&v2) == S_OK);
    base->lpVtbl->Release(base);
    assert(v2->lpVtbl->GetUserSid(v2, NULL) == E_POINTER);
    for (int i = 0; i < 4; i++) {
        user_count = 1;
        assert(sink->lpVtbl->SetUserArray(sink, &users) == S_OK && !held);
        LPWSTR sid = NULL;
        assert(v2->lpVtbl->GetUserSid(v2, &sid) == S_OK && !wcscmp(sid, sample));
        CoTaskMemFree(sid);
        if (i < 2) {
            user_count = i * 2;
            assert(sink->lpVtbl->SetUserArray(sink, &users) == S_OK);
        } else if (i == 2) {
            assert(sink->lpVtbl->SetUserArray(sink, NULL) == E_POINTER);
        } else {
            assert(p->lpVtbl->SetUsageScenario(p, CPUS_UNLOCK_WORKSTATION, 0) == S_OK);
        }
        sid = (LPWSTR)sample;
        assert(v2->lpVtbl->GetUserSid(v2, &sid) == S_FALSE && !sid);
    }
    v2->lpVtbl->Release(v2);
    sink->lpVtbl->Release(sink);
    wprintf(L"V2 user association and clearing passed.\n");
}

int main(int argc, char **argv) {
    BOOL live = argc == 2 && !strcmp(argv[1], "--watch-status");
    BOOL fixture = argc == 2 && !strcmp(argv[1], "--fixture");
    if (argc != 1 && !live && !fixture) return 2;
    if (fixture) {
        DWORD n = GetEnvironmentVariableW(L"FACEAUTH_TEST_SID", sample, ARRAYSIZE(sample));
        if (n < 10 || n >= ARRAYSIZE(sample) || wcsncmp(sample, L"S-1-5-21-", 9)
            || wcsspn(sample + 9, L"0123456789-") != n - 9) return 4;
    }
    wprintf(fixture ? L"Supplied SID fixture.\n" : L"Synthetic SID.\n");
    WCHAR path[MAX_PATH];
    DWORD length = GetModuleFileNameW(NULL, path, MAX_PATH);
    assert(length && length < MAX_PATH);
    WCHAR *name = wcsrchr(path, L'\\');
    assert(name && (name - path) + 1 + wcslen(L"FaceAuthTile.dll") < MAX_PATH);
    wcscpy(name + 1, L"FaceAuthTile.dll");
    HMODULE dll = LoadLibraryExW(path, NULL, LOAD_LIBRARY_SEARCH_SYSTEM32 | LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR);
    assert(dll);
    GetFactory get = (GetFactory)GetProcAddress(dll, "DllGetClassObject");
    UnloadCheck unload = (UnloadCheck)GetProcAddress(dll, "DllCanUnloadNow");
    assert(get && unload && unload() == S_OK);
    DisplayResult display = (DisplayResult)GetProcAddress(dll, "LabDisplayResult");
    assert(display);
    BOOL matched = FALSE;
    if (live) {
        matched = read_watcher(display);
        if (!matched) wprintf(L"No fresh watcher match available.\n");
    } else {
        FILETIME now;
        GetSystemTimeAsFileTime(&now);
        LONG64 stamp = ticks(now);
        assert(!display("Scan 1 result: 0", 16, stamp - 1200000000LL));
        assert(!display("Scan 1 result: 0", 16, stamp + 600000000LL));
        assert(!display("Scan 4 result: 0", 16, stamp));
        assert(!display("Scan 1 result: 00", 17, stamp));
        assert(!display("Scan 1 result: 0", 15, stamp));
        wprintf(L"Synthetic watcher test only.\n");
    }
    assert(!GetProcAddress(dll, "DllRegisterServer"));
    IClassFactory *factory = NULL;
    assert(get(&IID_IUnknown, &IID_IClassFactory, (void **)&factory) == CLASS_E_CLASSNOTAVAILABLE);
    assert(get(&LabClass, &IID_IClassFactory, (void **)&factory) == S_OK);
    assert(unload() == S_FALSE);
    assert(IClassFactory_LockServer(factory, TRUE) == S_OK);
    IClassFactory_Release(factory);
    assert(unload() == S_FALSE);
    assert(get(&LabClass, &IID_IClassFactory, (void **)&factory) == S_OK);
    assert(IClassFactory_LockServer(factory, FALSE) == S_OK);
    Provider *p = NULL;
    assert(IClassFactory_CreateInstance(factory, NULL, &IID_ICredentialProvider, (void **)&p) == S_OK);
    IClassFactory_Release(factory);
    assert(unload() == S_FALSE);
    assert(p->lpVtbl->SetUsageScenario(p, CPUS_CREDUI, 0) == E_NOTIMPL);
    assert(p->lpVtbl->SetUsageScenario(p, CPUS_CHANGE_PASSWORD, 0) == E_NOTIMPL);
    assert(p->lpVtbl->SetSerialization(p, NULL) == E_NOTIMPL);
    assert(p->lpVtbl->SetUsageScenario(p, CPUS_LOGON, 0) == S_OK);
    check_users(p);
    // Check matched AND rejected results for each scenario. In particular the
    // unlock test must see a positive match, even in a camera-free run.
    for (int scenario = 0; scenario < 2; scenario++) {
        BOOL unlock = scenario == 1;
        assert(p->lpVtbl->SetUsageScenario(
            p, unlock ? CPUS_UNLOCK_WORKSTATION : CPUS_LOGON, 0) == S_OK);
        for (int attempt = 0; attempt < (live ? 1 : 2); attempt++) {
            if (!live) {
                FILETIME now;
                GetSystemTimeAsFileTime(&now);
                matched = attempt == 0;
                const char *record = matched ? "Scan 1 result: 0" : "Scan 2 result: 46";
                assert(display(record, (DWORD)strlen(record), ticks(now)) == matched);
            }
            check_tile(p, unlock, matched, live);
        }
    }
    wprintf(L"Offline logon and unlock interface checks passed.\n");
    ICredentialProvider_Release(p);
    assert(unload() == S_OK);
    assert(FreeLibrary(dll));
    wprintf(L"DLL activation and unload passed.\n");
    return live && !matched ? 3 : 0;
}
