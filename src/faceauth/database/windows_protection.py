import ctypes as ct


class Blob(ct.Structure):
    _fields_ = [("size", ct.c_uint32), ("data", ct.c_void_p)]


def dpapi(data: bytes, *, decrypt: bool) -> bytes:
    if not 0 < len(data) <= 65536:
        raise ValueError("Invalid profile size")
    crypt = ct.WinDLL("crypt32.dll", use_last_error=True)
    free = ct.WinDLL("kernel32.dll").LocalFree
    free.argtypes = [ct.c_void_p]
    free.restype = ct.c_void_p
    transform = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    transform.argtypes = [
        ct.POINTER(Blob),
        ct.c_void_p,
        ct.c_void_p,
        ct.c_void_p,
        ct.c_void_p,
        ct.c_uint32,
        ct.POINTER(Blob),
    ]
    buf = ct.create_string_buffer(data)
    src, out = Blob(len(data), ct.addressof(buf)), Blob()
    try:
        # CRYPTPROTECT_UI_FORBIDDEN only. Never enable machine-wide decryption.
        if not transform(ct.byref(src), None, None, None, None, 1, ct.byref(out)):
            raise ct.WinError(ct.get_last_error())
        return ct.string_at(out.data, out.size)
    finally:
        ct.memset(src.data, 0, src.size)
        if out.data:
            ct.memset(out.data, 0, out.size)
            free(out.data)
