# Does Windows support offline unlock of a personal Microsoft account with an independent biometric authenticator?

I am developing a Windows 11 Home app that matches a face locally using a standard RGB camera. The PC is standalone, with a personal Microsoft account and no Entra or domain join. My immediate goal is unlocking the existing session after sleep. Cold boot is a separate scenario.

The app can recognize an enrolled face while the session is locked. A separate, unregistered Credential Provider prototype displays test results and returns no credential. I understand that [credential providers](https://learn.microsoft.com/en-us/windows/win32/secauthn/credential-providers-in-windows) collect credentials and that [authentication packages](https://learn.microsoft.com/en-us/windows/win32/secauthn/lsa-authentication-model) perform validation.

Is there a documented Windows enrollment and authentication protocol that lets an independent biometric authenticator unlock this specific account type offline, without storing or resubmitting the user's Windows password or PIN? System sign-in and recovery options must remain available, with Windows security protections intact.

If supported, which public API or partner program documents the account binding and credential requirements? If support is limited to local or managed identities, please clarify that distinction. I am looking for the supported trust model before considering implementation or deployment.
