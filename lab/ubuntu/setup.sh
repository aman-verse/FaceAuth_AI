#!/bin/bash
# Only run via the isolated Ubuntu VM seed.
set -euo pipefail
trap 'echo "FACEAUTH_SETUP_ERROR line $LINENO"' ERR
test "$(hostname)" = faceauth-lab
test "$(cat /sys/class/dmi/id/product_name)" = VirtualBox
test "$(id -u)" = 0
cd /opt/faceauth
export DEBIAN_FRONTEND=noninteractive
echo FACEAUTH_PACKAGES
if ! command -v pamtester >/dev/null; then
apt-get -o Acquire::Retries=3 update -qq
apt-get install -y --no-install-recommends python3-venv xserver-xorg xinit xfce4-session \
  xfwm4 xfce4-panel xfdesktop4 xfce4-terminal xfce4-screensaver dbus-x11 \
  fonts-dejavu-core xserver-xorg-video-vmware lightdm lightdm-gtk-greeter \
  pamtester v4l-utils
fi
systemctl stop lightdm || true
if ! modprobe uvcvideo; then
  apt-get install -y --no-install-recommends "linux-modules-extra-$(uname -r)" || true
  modprobe uvcvideo || echo FACEAUTH_CAMERA_DRIVER_MISSING
fi
echo FACEAUTH_MODELS
v4l2-ctl --list-devices || true
python3 -m venv env
env/bin/pip install --disable-pip-version-check --only-binary=:all: \
  opencv-python-headless==4.12.0.88 numpy==2.2.6
echo /opt/faceauth/src > env/lib/python3.12/site-packages/faceauth.pth
env/bin/python -I -c 'from faceauth.detection.face_detector import FaceDetector; from faceauth.recognition.face_encoder import FaceEncoder; FaceDetector(0.85); FaceEncoder()'
echo FACEAUTH_MODELS_OK
service=/etc/pam.d/xfce4-screensaver
test -f "$service"
rule='^(@include|auth[[:space:]]+include)[[:space:]]+common-auth[[:space:]]*$'
test "$(grep -Ec "$rule" "$service")" = 1
test ! -e original-pam
cp "$service" original-pam
cat > verify <<'EOF'
#!/bin/sh
exec /usr/bin/timeout -k 1 10 /opt/faceauth/env/bin/python -I /opt/faceauth/lab/ubuntu/face.py verify
EOF
chmod 755 verify
awk -v rule="$rule" '$0 ~ rule {print "auth sufficient pam_exec.so quiet /opt/faceauth/verify"} {print}' original-pam > lab-pam
grep -q 'pam_exec.so' lab-pam
install -m 644 lab-pam "$service"
if runuser -u faceguest -- pamtester xfce4-screensaver faceguest authenticate </dev/null; then
  install -m 644 original-pam "$service"
  exit 1
fi
echo FACEAUTH_UNENROLLED_REJECTED
install -d -o faceguest -g faceguest /home/faceguest/Desktop
cat > /usr/local/bin/faceauth-enroll <<'EOF'
#!/bin/sh
exec /opt/faceauth/env/bin/python -I /opt/faceauth/lab/ubuntu/face.py enroll
EOF
chmod 755 /usr/local/bin/faceauth-enroll
cat > /usr/share/applications/faceauth-enroll.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=FaceAuth Enrollment
Exec=xfce4-terminal --hold -x faceauth-enroll
Categories=Utility;
EOF
mkdir -p /etc/lightdm/lightdm.conf.d
printf '[Seat:*]\nuser-session=xfce\ngreeter-session=lightdm-gtk-greeter\n' > /etc/lightdm/lightdm.conf.d/70-lab.conf
cat > /opt/faceauth/password-setup <<'EOF'
#!/bin/bash
set -e
test "$(passwd -S faceguest | cut -d' ' -f2)" = L
export TERM=linux
clear
echo 'FaceAuth Ubuntu lab | Set a NEW test password for faceguest.'
echo 'Do not reuse your Windows password. Input stays hidden.'
until passwd faceguest; do sleep 2; done
echo FACEAUTH_PASSWORD_READY >/dev/ttyS0
systemctl start lightdm
EOF
chmod 700 password-setup
echo FACEAUTH_READY_FOR_LOCAL_PASSWORD
openvt -c 8 -s -- /opt/faceauth/password-setup
