#!/usr/bin/env bash
# Install or update the Doodlify backend on a fresh Ubuntu 24.04 server (for example AWS EC2).
#
#   sudo bash setup.sh https://your-site.vercel.app
#
# The argument is the website address allowed to use the backend (ALLOWED_ORIGINS).
# Leave it out to allow any website for now. Run the same command again to update.
#
# Optional settings:
#   REPO=https://github.com/you/doodlify.git   which repository to install from
#   DOMAIN=api.example.com                    your own domain (default: <server-ip>.sslip.io)
set -euo pipefail

ORIGINS="${1:-*}"
REPO="${REPO:-https://github.com/sidxhdev/doodlify.git}"
DIR=/opt/doodlify

if [ "$(id -u)" -ne 0 ]; then
  echo "Please run with sudo:  sudo bash setup.sh $*"
  exit 1
fi

# 1. Swap space: a safety net so a small server does not run out of memory.
if ! swapon --show | grep -q .; then
  echo "Adding 2 GB of swap..."
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile >/dev/null
  swapon /swapfile
  echo "/swapfile none swap sw 0 0" >> /etc/fstab
fi

# 2. Docker and git, from Ubuntu's own packages.
if ! command -v docker >/dev/null || ! docker compose version >/dev/null 2>&1; then
  echo "Installing Docker..."
  apt-get update -qq
  apt-get install -y -qq docker.io docker-compose-v2 git >/dev/null
  systemctl enable --now docker
fi

# 3. Get or update the code.
if [ -d "$DIR/.git" ]; then
  echo "Updating the code..."
  git -C "$DIR" pull --ff-only
else
  echo "Downloading the code..."
  git clone --depth 1 "$REPO" "$DIR"
fi

# 4. Web address. sslip.io turns the server's IP into a free name that HTTPS works with.
if [ -z "${DOMAIN:-}" ]; then
  IP="$(curl -fsS https://checkip.amazonaws.com)"
  DOMAIN="$(echo "$IP" | tr . -).sslip.io"
fi
cat > "$DIR/deploy/aws/.env" <<EOF
DOMAIN=$DOMAIN
ALLOWED_ORIGINS=$ORIGINS
EOF

# 5. Build and start (the first build takes about 10 minutes).
echo "Building and starting Doodlify..."
cd "$DIR/deploy/aws"
docker compose up -d --build
docker image prune -f >/dev/null

echo
echo "Done. Your backend address is:"
echo "  https://$DOMAIN"
echo "Check it (may take a minute for HTTPS to be ready):"
echo "  https://$DOMAIN/api/health"
