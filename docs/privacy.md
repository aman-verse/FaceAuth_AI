# Privacy and limitations

Saved mode uses %LOCALAPPDATA%\FaceAuth_AI\profiles.sqlite3 on Windows and ~/.local/share/FaceAuth_AI/profiles.sqlite3 on Linux. The program stores no raw camera images. Enrollment captures biometric features only after YES and persists them only after SAVE. Temporary recognition never opens this database.

## Key handling

The optional Windows lid watcher can save a separate copy of the active
face embeddings at `%LOCALAPPDATA%\FaceAuth_AI\lid-profile.dpapi`.
Windows protects it with [current-user DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata).
Other software running as that user can potentially decrypt it without
the app passphrase. The copy contains no vault key or password. A profile
change invalidates matching but does not erase this file. Close the watcher
and choose REMOVE in scripts/ConfigureLid.cmd before deleting your profile
or uninstalling. Disabling startup alone leaves the file in place.

Use a unique, long passphrase and keep it in your password manager. Opening the desktop vault derives a 256-bit key using scrypt with a random 16-byte database salt, N of 131072, r of 8 and p of 1. The database stores the salt and an encrypted verification value. No passphrase or key is written by the application. Losing the passphrase makes the desktop vault inaccessible.

Each embedding uses AES-GCM with a fresh 12-byte random nonce. The model name, user ID and alias are authenticated with the embedding. See the [cryptography AES-GCM documentation](https://cryptography.io/en/latest/hazmat/primitives/aead/) and [OWASP password storage guidance](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

## What remains visible

Aliases, dates, activation flags, retry state, model identifiers, timestamps, similarity scores, outcomes and failure reasons are readable in SQLite. Anyone with database write access may alter metadata. Protect the OS account and backups. Names may remain in terminal scrollback. Decrypted samples and keys are present in process memory during use. Python cannot guarantee memory erasure.

Use D to delete a profile. Its sample rows are removed and prior events lose the user reference. Use C to clear history. Old events are pruned on app unlock, history access and attempt recording according to privacy.log_retention_days, initially 30. No pruning runs while the app is closed. Backups may retain deleted information.

## Desktop controls

Enrollment in the desktop app stops after 90 seconds and discards unfinished samples. On Linux the database file is restricted to its owner. The standalone app keeps settings beside the per-user database. The release archives include program resources and the pretrained models. Do not add your own profile database or evaluation images to a release.

The Lock app button returns to passphrase entry. In Profiles, deleting a profile removes its samples and unlinks its events. Disabling retains the samples. History exports include UTC times, aliases, results, liveness and failure reasons. These CSV files are unencrypted and remain until you delete them separately. Save exports outside synced folders if you need them to stay local.

## Demo boundaries

The menu remains available until you quit. Only use the camera with consenting participants. By default, authentication checks a randomized head turn. The optional Face only demo skips movement, can accept a photograph and records face_only in history. Only the outcome is added to history. The app does not save landmark coordinates or motion video. Older entries and attempts without an established match can show not_checked.

An RGB camera measures apparent movement in two dimensions. A head turn cannot reliably prevent presentation attacks, sophisticated video replay or deepfakes. Recognition and gesture thresholds are uncalibrated. People with limited neck mobility may be unable to complete the gesture. Keep this demo separate from sensitive information and OS access. Timeouts are checked between frames and cannot interrupt a blocked camera driver.
