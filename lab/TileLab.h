// Offline COM contract test. No registration, credential input or sign-in.
#define COBJMACROS
#include <windows.h>
#include <initguid.h>
#include <credentialprovider.h>
#include <assert.h>
#include <stdio.h>

typedef ICredentialProvider Provider;
typedef ICredentialProviderCredential Tile;
typedef CREDENTIAL_PROVIDER_CREDENTIAL_SERIALIZATION Serialization;
typedef CREDENTIAL_PROVIDER_FIELD_DESCRIPTOR Field;
typedef CREDENTIAL_PROVIDER_STATUS_ICON Icon;

static const GUID LabClass = {0x7fd8ca65,0x643e,0x4edf,{0x9c,0xf3,0xb0,0x54,0x91,0xaa,0x70,0xef}};
