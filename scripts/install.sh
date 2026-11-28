#!/usr/bin/env bash
# Install `mp` into ~/.local/bin (no `uv run` needed).
set -euo pipefail

SOURCE="$(readlink -f "${BASH_SOURCE[0]}")"
ROOT="$(cd "$(dirname "$SOURCE")/.." && pwd)"
BIN_DIR="$HOME/.local/bin"

mkdir -p "$BIN_DIR"
cat > "$BIN_DIR/mp" <<EOF
#!/usr/bin/env bash
set -euo pipefail
cd "$ROOT"
exec uv run mp "\$@"
EOF
chmod +x "$BIN_DIR/mp"

echo "installed: $BIN_DIR/mp"
echo "usage: mp --help"