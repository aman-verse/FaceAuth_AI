#include "TileLab.h"
#define Tile ICredentialProviderCredential2
static volatile LONG references, locks;

// Untrusted diagnostic input. Only the read-only label uses this value.
static volatile LONG64 matched_at;
static BOOL recent(LONG64 stamp) {
    FILETIME now;
    GetSystemTimeAsFileTime(&now);
    LONG64 ticks = ((LONG64)now.dwHighDateTime << 32) | now.dwLowDateTime;
    return stamp > 0 && stamp <= ticks && ticks - stamp < 1200000000LL;
}

BOOL WINAPI LabDisplayResult(const char *line, DWORD length, LONG64 stamp) {
    static const char pattern[] = "Scan 1 result: 0";
    BOOL valid = line && length == sizeof(pattern) - 1 && recent(stamp)
        && !memcmp(line, pattern, 5) && line[5] >= '1' && line[5] <= '3'
        && !memcmp(line + 6, pattern + 6, sizeof(pattern) - 7);
    InterlockedExchange64(&matched_at, valid ? stamp : 0);
    return valid;
}
// Static interfaces live for the entire test process.
#define IDENTITY(T, iid) \
static ULONG WINAPI T##Add(T *self) { return InterlockedIncrement(&references); } \
static ULONG WINAPI T##Release(T *self) { return InterlockedDecrement(&references); } \
static HRESULT WINAPI T##Query(T *self, REFIID id, void **out) { \
    if (!out) return E_POINTER; \
    *out = NULL; \
    if (!IsEqualIID(id, &IID_IUnknown) && !IsEqualIID(id, &iid)) return E_NOINTERFACE; \
    *out = self; T##Add(self); return S_OK; \
}
static ULONG WINAPI TileAdd(Tile *t) { return InterlockedIncrement(&references); }
static ULONG WINAPI TileRelease(Tile *t) { return InterlockedDecrement(&references); }
static HRESULT WINAPI TileQuery(Tile *t, REFIID id, void **out) {
    if (!out) return E_POINTER;
    *out = NULL;
    if (!IsEqualIID(id, &IID_IUnknown) && !IsEqualIID(id, &IID_ICredentialProviderCredential)
        && !IsEqualIID(id, &IID_ICredentialProviderCredential2)) return E_NOINTERFACE;
    *out = t;
    TileAdd(t);
    return S_OK;
}

static HRESULT copy_text(LPCWSTR value, LPWSTR *out) {
    if (!out) return E_POINTER;
    size_t size = (wcslen(value) + 1) * sizeof(WCHAR);
    *out = CoTaskMemAlloc(size);
    if (!*out) return E_OUTOFMEMORY;
    memcpy(*out, value, size);
    return S_OK;
}

// Offline singleton. A display association never comes from the watcher.
static SRWLOCK sid_lock = SRWLOCK_INIT;
static WCHAR association[192];
static HRESULT WINAPI user_sid(Tile *t, LPWSTR *out) {
    if (!out) return E_POINTER;
    *out = NULL;
    AcquireSRWLockShared(&sid_lock);
    HRESULT hr = association[0] ? copy_text(association, out) : S_FALSE;
    ReleaseSRWLockShared(&sid_lock);
    return hr;
}
typedef ICredentialProviderSetUserArray UserSink;
static HRESULT WINAPI set_users(UserSink *sink, ICredentialProviderUserArray *users) {
    WCHAR next[ARRAYSIZE(association)] = {0};
    DWORD n = 0;
    HRESULT hr = users ? users->lpVtbl->GetCount(users, &n) : E_POINTER;
    if (hr == S_OK && n == 1) {
        ICredentialProviderUser *user = NULL;
        hr = users->lpVtbl->GetAt(users, 0, &user);
        if (hr == S_OK && !user) hr = E_UNEXPECTED;
        if (hr == S_OK) {
            LPWSTR sid = NULL;
            hr = user->lpVtbl->GetSid(user, &sid);
            if (hr == S_OK) {
                if (!sid || !*sid || wcslen(sid) >= ARRAYSIZE(next)) hr = E_INVALIDARG;
                else wcscpy(next, sid);
            }
            CoTaskMemFree(sid);
            user->lpVtbl->Release(user);
        }
    }
    AcquireSRWLockExclusive(&sid_lock);
    memcpy(association, next, sizeof(next));
    ReleaseSRWLockExclusive(&sid_lock);
    return hr;
}
static HRESULT WINAPI selected(Tile *t, BOOL *automatic) {
    if (!automatic) return E_POINTER;
    *automatic = FALSE;
    return S_OK;
}
static HRESULT WINAPI state(Tile *t, DWORD i, CREDENTIAL_PROVIDER_FIELD_STATE *s,
                            CREDENTIAL_PROVIDER_FIELD_INTERACTIVE_STATE *action) {
    if (!s || !action) return E_POINTER;
    if (i > 1) return E_INVALIDARG;
    *s = i ? CPFS_DISPLAY_IN_SELECTED_TILE : CPFS_DISPLAY_IN_BOTH;
    *action = CPFIS_NONE;
    return S_OK;
}
static HRESULT WINAPI label(Tile *t, DWORD i, LPWSTR *out) {
    if (i > 1) return E_INVALIDARG;
    if (i && recent(InterlockedCompareExchange64(&matched_at, 0, 0)))
        return copy_text(L"Watcher reported a recent match. Windows sign-in still required.", out);
    return copy_text(i ? L"Face comparison only. Use a Windows sign-in option."
                       : L"FaceAuth VM test", out);
}
static HRESULT WINAPI serialize(Tile *t, CREDENTIAL_PROVIDER_GET_SERIALIZATION_RESPONSE *response,
                                Serialization *data, LPWSTR *message, Icon *icon) {
    if (!response || !data) return E_POINTER;
    *response = CPGSR_NO_CREDENTIAL_NOT_FINISHED;
    ZeroMemory(data, sizeof(*data));
    if (message) *message = NULL;
    if (icon) *icon = CPSI_NONE;
    return S_OK;
}
static HRESULT WINAPI advise(Tile *t, ICredentialProviderCredentialEvents *e) { return S_OK; }
static HRESULT WINAPI idle(Tile *t) { return S_OK; }
#define UNUSED_METHOD(name, ...) static HRESULT WINAPI name(Tile *t, DWORD i, __VA_ARGS__) { return E_NOTIMPL; }
UNUSED_METHOD(bitmap, HBITMAP *b)
UNUSED_METHOD(checkbox, BOOL *v, LPWSTR *s)
UNUSED_METHOD(submit, DWORD *v)
UNUSED_METHOD(options, DWORD *v, DWORD *w)
UNUSED_METHOD(option, DWORD v, LPWSTR *s)
UNUSED_METHOD(set_text, LPCWSTR s)
UNUSED_METHOD(set_check, BOOL v)
UNUSED_METHOD(set_option, DWORD v)
static HRESULT WINAPI link_click(Tile *t, DWORD i) { return E_NOTIMPL; }
static HRESULT WINAPI result(Tile *t, NTSTATUS a, NTSTATUS b, LPWSTR *s, Icon *icon) {
    if (s) *s = NULL;
    if (icon) *icon = CPSI_NONE;
    return S_OK;
}
static ICredentialProviderCredential2Vtbl tile_methods = {
    TileQuery, TileAdd, TileRelease, advise, idle, selected, idle, state, label,
    bitmap, checkbox, submit, options, option, set_text, set_check, set_option,
    link_click, serialize, result, user_sid
};
static Tile tile = { &tile_methods };

static HRESULT WINAPI usage(Provider *p, CREDENTIAL_PROVIDER_USAGE_SCENARIO scenario, DWORD flags) {
    set_users(NULL, NULL);
    return scenario == CPUS_LOGON || scenario == CPUS_UNLOCK_WORKSTATION ? S_OK : E_NOTIMPL;
}
static HRESULT WINAPI reject(Provider *p, const Serialization *data) { return E_NOTIMPL; }
static HRESULT WINAPI subscribe(Provider *p, ICredentialProviderEvents *e, UINT_PTR ctx) { return S_OK; }
static HRESULT WINAPI unsubscribe(Provider *p) { return S_OK; }
static HRESULT WINAPI fields(Provider *p, DWORD *n) {
    if (!n) return E_POINTER;
    *n = 2;
    return S_OK;
}
static HRESULT WINAPI descriptor(Provider *p, DWORD i, Field **out) {
    if (!out) return E_POINTER;
    *out = NULL;
    if (i > 1) return E_INVALIDARG;
    Field *f = CoTaskMemAlloc(sizeof(*f));
    if (!f) return E_OUTOFMEMORY;
    ZeroMemory(f, sizeof(*f));
    f->dwFieldID = i;
    f->cpft = i ? CPFT_SMALL_TEXT : CPFT_LARGE_TEXT;
    HRESULT hr = copy_text(i ? L"Status" : L"FaceAuth", &f->pszLabel);
    if (FAILED(hr)) { CoTaskMemFree(f); return hr; }
    *out = f;
    return S_OK;
}
static HRESULT WINAPI count(Provider *p, DWORD *n, DWORD *index, BOOL *automatic) {
    if (!n || !index || !automatic) return E_POINTER;
    *n = 1;
    *index = (DWORD)-1;
    *automatic = FALSE;
    return S_OK;
}
static HRESULT WINAPI get_tile(Provider *p, DWORD i, ICredentialProviderCredential **out) {
    if (!out) return E_POINTER;
    *out = NULL;
    if (i) return E_INVALIDARG;
    *out = (ICredentialProviderCredential *)&tile;
    TileAdd(&tile);
    return S_OK;
}
static Provider provider;
static UserSink sink;
static HRESULT WINAPI ProviderQuery(Provider *p, REFIID id, void **out) {
    if (!out) return E_POINTER;
    *out = NULL;
    if (IsEqualIID(id, &IID_IUnknown) || IsEqualIID(id, &IID_ICredentialProvider)) *out = p;
    else if (IsEqualIID(id, &IID_ICredentialProviderSetUserArray)) *out = &sink;
    else return E_NOINTERFACE;
    InterlockedIncrement(&references);
    return S_OK;
}
static ULONG WINAPI ProviderAdd(Provider *p) { return InterlockedIncrement(&references); }
static ULONG WINAPI ProviderRelease(Provider *p) { return InterlockedDecrement(&references); }
static HRESULT WINAPI sink_query(UserSink *s, REFIID id, void **out) {
    return ProviderQuery(&provider, id, out);
}
static ULONG WINAPI sink_add(UserSink *s) { return ProviderAdd(&provider); }
static ULONG WINAPI sink_release(UserSink *s) { return ProviderRelease(&provider); }
static ICredentialProviderSetUserArrayVtbl sink_methods = {sink_query, sink_add, sink_release, set_users};
static UserSink sink = {&sink_methods};
static ICredentialProviderVtbl methods = {
    ProviderQuery, ProviderAdd, ProviderRelease, usage, reject, subscribe,
    unsubscribe, fields, descriptor, count, get_tile
};


IDENTITY(IClassFactory, IID_IClassFactory)
static Provider provider = { &methods };

static HRESULT WINAPI create(IClassFactory *factory, IUnknown *outer, REFIID iid, void **out) {
    if (!out) return E_POINTER;
    *out = NULL;
    if (outer) return CLASS_E_NOAGGREGATION;
    return ProviderQuery(&provider, iid, out);
}

static HRESULT WINAPI lock_server(IClassFactory *factory, BOOL hold) {
    if (hold) InterlockedIncrement(&locks);
    else InterlockedDecrement(&locks);
    return S_OK;
}

static IClassFactoryVtbl factory_methods = {
    IClassFactoryQuery, IClassFactoryAdd, IClassFactoryRelease, create, lock_server
};
static IClassFactory factory = { &factory_methods };

HRESULT WINAPI DllGetClassObject(REFCLSID cls, REFIID iid, void **out) {
    if (!out) return E_POINTER;
    *out = NULL;
    if (!IsEqualCLSID(cls, &LabClass)) return CLASS_E_CLASSNOTAVAILABLE;
    return IClassFactoryQuery(&factory, iid, out);
}

HRESULT WINAPI DllCanUnloadNow(void) {
    return references || locks ? S_FALSE : S_OK;
}
