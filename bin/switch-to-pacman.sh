#!/bin/bash
# ==============================================================================
# Switch Anki from manual /usr/local tarball to official Arch package (extra/anki)
# ==============================================================================
set -e

if [ "$EUID" -ne 0 ]; then
  echo "Error: This script must be run with sudo or as root:"
  echo "  sudo ~/scripts/anki/switch-to-pacman.sh"
  exit 1
fi

echo "==> Step 1: Cleaning up manual /usr/local Anki installation..."
if [ -f "/usr/local/share/anki/uninstall.sh" ]; then
  /usr/local/share/anki/uninstall.sh
else
  rm -rf /usr/local/share/anki
  rm -f /usr/local/bin/anki
  rm -f /usr/local/share/pixmaps/anki.*
  rm -f /usr/local/share/applications/anki.desktop
  rm -f /usr/local/share/man/man1/anki.1
fi

echo "==> Step 2: Installing official Arch repository package (extra/anki)..."
pacman -Sy --noconfirm anki

echo "==> Step 3: Verifying installation..."
which anki
anki_version=$(anki --version 2>&1 || true)
echo "Anki is now installed at $(which anki): $anki_version"

echo "=============================================================================="
echo "Success! Anki is now managed by pacman."
echo "From now on, running 'omarchy update', 'yay', or 'sudo pacman -Syu' will"
echo "automatically keep Anki up to date alongside your system packages."
echo "Your user profile data in ~/.local/share/Anki2 was completely untouched."
echo "=============================================================================="
