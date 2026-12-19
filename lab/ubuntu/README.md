# FaceAuth on Ubuntu in VirtualBox

## Guest test on 19 December 2026

Ubuntu detected the HP HD Camera through VirtualBox at `/dev/video0`.
The Xfce PAM service rejected a test without enrollment or password input.
Enrollment then completed with 20 samples. After a manual Xfce lock and a
Shift key wake, the guest showed its lock dialog and returned to the same
desktop. The locker reported inactive. A separate run of
`pamtester xfce4-screensaver faceguest authenticate </dev/null` reported
successful authentication. This did not test a different person's face,
photo resistance, password recovery, a physical lid event or cold boot.

This experiment covers the Xfce screen locker in the dedicated Ubuntu guest.
The initial desktop login uses the local test password. A VirtualBox guest
cannot unlock its Windows host or receive a laptop lid event reliably.
The locker starts the camera when it requests authentication. Wake the
display with a key if the password box is hidden.

The RGB matcher has **no spoof protection**. A photograph or video may
pass. Use only a disposable VM with no personal files. The local test
profile is an unencrypted array of face embeddings protected by Unix file
permissions. Someone controlling the signed-in test session could replace it.
Do not use this configuration on a real workstation.

## First test

1. In the VM's password setup console choose a unique test password twice.
   Sign into Xfce as `faceguest`. Keep this password for recovery.
2. Before enrolling, lock the guest with `xfce4-screensaver-command --lock`
   from its terminal. Confirm it stays locked and the password works.
3. In **Applications → Accessories → FaceAuth Enrollment** or a terminal
   running `faceauth-enroll`, confirm local storage by entering `YES`.
   Face the webcam until **Enrollment complete** appears.
4. Lock again with the camera covered. Confirm that a failed scan leaves
   the session locked and offers password entry. Unlock with the password.
5. Lock once more, uncover the camera and wake the lock screen. Only an
   actual return to the existing desktop without typing counts as success.
   A timeout or camera error should lead to the password prompt.

The helper reads only the test account's `~/.faceauth-lab/profile.npy`.
Delete this one file from the guest to remove the enrollment. Re-enrollment
replaces it on success. Discard the disposable VM to remove the integration.
The original locker configuration is saved at `/opt/faceauth/original-pam`.

## Lab build

Use an empty VirtualBox guest with an Ubuntu Noble amd64 cloud disk cloned
to a dynamically allocated 20 GB VDI, one virtual CPU, VMSVGA, xHCI, NAT,
and a serial log. Run `python lab/ubuntu/seed.py` with pycdlib 1.14.0 and
mount `build/faceauth-seed-v2.iso` as the first DVD before first boot. The DVD
contains only the listed code, configuration and models. No existing profiles
are imported. Attach the webcam via VirtualBox's Devices menu after boot.
It may need reattaching after a restart. Allow the packages to finish
installing before using the guest. The setup requires internet access.

The PAM change is limited to the guest's `xfce4-screensaver` service.
The verifier checks the service, operation, account and user ID, and
rejects remote requests. An external timeout bounds the attempt even if the
camera stalls. The existing common password stack remains in place.
