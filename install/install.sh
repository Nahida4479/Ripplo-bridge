#!/usr/bin/env bash
set -euo pipefail

REPO="Nahida4479/Ripplo-bridge"
BRANCH="${RIPPLO_BRANCH:-main}"
DIR="${RIPPLO_DIR:-/opt/ripplo-bridge}"
BIN="${RIPPLO_BIN:-/usr/local/bin}"
SVC="ripplo-bridge"
SVC_USER="ripplo-bridge"
TOTAL=8
STEP=0
LOG="$(mktemp)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP" "$LOG"' EXIT

draw() {
  local pct=$1 msg=$2 w=30
  local fill=$((pct * w / 100))
  local bar
  bar="$(printf '%*s' "$fill" '' | tr ' ' '#')$(printf '%*s' $((w - fill)) '' | tr ' ' '-')"
  printf '\r\033[K[%s] %3d%%  %s' "$bar" "$pct" "$msg"
}

step() {
  draw $((STEP * 100 / TOTAL)) "$1"
  STEP=$((STEP + 1))
}

fail() {
  printf '\n\033[31mInstallation failed: %s\033[0m\n' "$1" >&2
  [ -s "$LOG" ] && tail -n 15 "$LOG" >&2
  exit 1
}

run() {
  "$@" >>"$LOG" 2>&1 || fail "$*"
}

as_root() {
  if [ "$(id -u)" -eq 0 ]; then run "$@"
  elif command -v sudo >/dev/null 2>&1; then run sudo "$@"
  else fail "root or sudo is required to install system packages"
  fi
}

[ "$(uname -s)" = "Linux" ] || fail "only Linux is supported"

OS_NAME="Linux"
OS_ID=""
OS_LIKE=""
if [ -r /etc/os-release ]; then
  . /etc/os-release
  OS_NAME="${PRETTY_NAME:-Linux}"
  OS_ID="${ID:-}"
  OS_LIKE="${ID_LIKE:-}"
fi

PM=""
for c in apt-get dnf pacman zypper apk; do
  if command -v "$c" >/dev/null 2>&1; then PM="$c"; break; fi
done

UPDATING=0
[ -f "$DIR/.installed" ] && UPDATING=1
SYSTEMD=0
[ -d /run/systemd/system ] && command -v systemctl >/dev/null 2>&1 && SYSTEMD=1

printf 'Ripplo-bridge installer\nSystem: %s (%s)\n' "$OS_NAME" "$(uname -m)"
[ "$UPDATING" -eq 1 ] && echo "Already installed, updating." || echo "Fresh install."
echo

step "Checking system packages"
need=0
for b in python3 curl tar; do command -v "$b" >/dev/null 2>&1 || need=1; done
python3 -c 'import venv, ensurepip' >/dev/null 2>&1 || need=1
if [ "$need" -eq 1 ]; then
  step "Installing system packages ($PM)"
  case "$PM" in
    apt-get) as_root apt-get update; as_root apt-get install -y python3 python3-venv python3-pip curl tar ;;
    dnf) as_root dnf install -y python3 python3-pip curl tar ;;
    pacman) as_root pacman -Sy --noconfirm --needed python python-pip curl tar ;;
    zypper) as_root zypper --non-interactive install python3 python3-pip curl tar ;;
    apk) as_root apk add python3 py3-pip curl tar ;;
    *) fail "unknown package manager, install python3 with venv, curl and tar manually" ;;
  esac
else
  step "System packages already present"
fi

step "Downloading Ripplo-bridge ($BRANCH)"
run curl -fsSL "https://codeload.github.com/$REPO/tar.gz/refs/heads/$BRANCH" -o "$TMP/src.tar.gz"
run tar -xzf "$TMP/src.tar.gz" -C "$TMP"
SRC="$(find "$TMP" -mindepth 1 -maxdepth 1 -type d | head -n 1)"
[ -f "$SRC/requirements.txt" ] || fail "downloaded archive looks wrong"

step "Copying files to $DIR"
as_root mkdir -p "$DIR"
as_root rm -rf "$DIR/ripplo_bridge"
as_root cp -r "$SRC/ripplo_bridge" "$DIR/ripplo_bridge"
as_root cp "$SRC/requirements.txt" "$DIR/requirements.txt"

step "Installing Python dependencies"
[ -x "$DIR/venv/bin/python" ] || as_root python3 -m venv "$DIR/venv"
as_root "$DIR/venv/bin/python" -m pip install --upgrade pip
as_root "$DIR/venv/bin/python" -m pip install --upgrade -r "$DIR/requirements.txt"

step "Creating the ripplo-bridge command"
printf '#!/usr/bin/env bash\nexec "%s/venv/bin/python" "%s/ripplo_bridge/bridge.py" "$@"\n' "$DIR" "$DIR" >"$TMP/cmd"
as_root install -m 755 "$TMP/cmd" "$BIN/ripplo-bridge"

step "Setting up the systemd service"
if [ "$SYSTEMD" -eq 1 ]; then
  id "$SVC_USER" >/dev/null 2>&1 || as_root useradd --system --no-create-home --shell /usr/sbin/nologin "$SVC_USER"
  for g in dialout uucp bluetooth; do
    getent group "$g" >/dev/null 2>&1 && as_root usermod -aG "$g" "$SVC_USER"
  done
  as_root chown -R "$SVC_USER" "$DIR"
  cat >"$TMP/unit" <<UNIT
[Unit]
Description=Ripplo bridge
After=network-online.target bluetooth.target
Wants=network-online.target

[Service]
Type=simple
User=$SVC_USER
ExecStart=$BIN/ripplo-bridge
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT
  as_root install -m 644 "$TMP/unit" "/etc/systemd/system/$SVC.service"
  as_root systemctl daemon-reload
  as_root systemctl enable "$SVC"
  as_root systemctl restart "$SVC"
else
  step "systemd not found, skipping the service"
fi
date -u +%Y-%m-%dT%H:%M:%SZ >"$TMP/stamp"
as_root install -m 644 "$TMP/stamp" "$DIR/.installed"

draw 100 "Done"
echo
echo
if [ "$UPDATING" -eq 1 ]; then
  echo "Ripplo-bridge was updated in $DIR."
else
  echo "Ripplo-bridge was installed in $DIR."
fi
if [ "$SYSTEMD" -eq 1 ]; then
  echo "Service: systemctl status $SVC (starts at boot). Logs: journalctl -u $SVC -f"
else
  echo "Run it with: ripplo-bridge"
fi
