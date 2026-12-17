#!/bin/bash
# Build a distributable macOS .dmg installer for MiniSkydive (app + embedded backend + Applications link).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
ROOT="$(cd "$APP_DIR/.." && pwd)"

ARCH="$(uname -m)"
VOL_NAME="${SKYDIVE_VOL_NAME:-MiniSkydive}"
APP_NAME="${SKYDIVE_APP_NAME:-MiniSkydive.app}"
OUT_DIR="$ROOT/dist"
DMG_NAME="${SKYDIVE_DMG_NAME:-MiniSkydive-macOS-${ARCH}.dmg}"
DMG_PATH="$OUT_DIR/$DMG_NAME"

# Only use an explicit Apple Developer ID if provided via SKYDIVE_SIGN_ID;
# otherwise use universal Apple Silicon ad-hoc signing (`-`) so the DMG runs on ANY user's Mac
# (never embed a machine-local self-signed dev certificate into a public DMG).
SIGN_ID="${SKYDIVE_SIGN_ID:-}"

echo "==> Step 1/4: Building Release app bundle"
"$SCRIPT_DIR/bundle.sh"

mkdir -p "$OUT_DIR"
STAGE="$(mktemp -d "${TMPDIR:-/tmp}/miniskydive-dmg.XXXXXXXX")"
trap 'rm -rf "$STAGE"' EXIT

DMG_ROOT="$STAGE/dmg"
mkdir -p "$DMG_ROOT"

echo "==> Step 2/4: Staging $APP_NAME with embedded Python backend"
DEST_APP="$DMG_ROOT/$APP_NAME"
cp -R "$APP_DIR/build/MiniSkydive.app" "$DEST_APP"

BACKEND_DIR="$DEST_APP/Contents/Resources/backend"
mkdir -p "$BACKEND_DIR"
cp "$ROOT/pyproject.toml" "$BACKEND_DIR/pyproject.toml"
cp "$ROOT/config.toml" "$BACKEND_DIR/config.toml"
rsync -a --exclude '__pycache__' --exclude '*.pyc' --exclude '*.pyo' --exclude '*.egg-info' --exclude '.DS_Store' \
  "$ROOT/src" "$BACKEND_DIR/"


cat > "$BACKEND_DIR/setup_runtime.sh" <<'SETUP'
#!/bin/bash
# First-launch bootstrap for standalone MiniSkydive.app installed from DMG.
set -euo pipefail
BACKEND_DIR="$(cd "$(dirname "$0")" && pwd)"
SUPPORT_DIR="${1:-$HOME/Library/Application Support/Skydive-Agent}"
VENV_DIR="$SUPPORT_DIR/venv"
READY_STAMP="$VENV_DIR/.miniskydive_text_ready"

mkdir -p "$SUPPORT_DIR"

verify_venv() {
  [ -x "$VENV_DIR/bin/python" ] && "$VENV_DIR/bin/python" -c "
import skydive_agent, Quartz
" >/dev/null 2>&1
}

if [ -f "$READY_STAMP" ] && verify_venv; then
  exit 0
fi

# Stage read-only bundle backend into a writable temp dir so pip/uv never writes inside .app
TMP_BUILD="$(mktemp -d "${TMPDIR:-/tmp}/skydive-pkg.XXXXXXXX")"
trap 'rm -rf "$TMP_BUILD"' EXIT
cp -R "$BACKEND_DIR/pyproject.toml" "$BACKEND_DIR/src" "$TMP_BUILD/"

export PATH="/opt/homebrew/bin:/usr/local/bin:/Library/Frameworks/Python.framework/Versions/3.13/bin:/Library/Frameworks/Python.framework/Versions/3.12/bin:/Library/Frameworks/Python.framework/Versions/3.11/bin:$HOME/miniconda3/bin:$HOME/anaconda3/bin:/opt/anaconda3/bin:$HOME/miniforge3/bin:$HOME/.pyenv/shims:$SUPPORT_DIR/bin:$HOME/.local/bin:$HOME/.cargo/bin:$PATH"

find_python311() {
  for cand in python3.12 python3.13 python3.11 python3; do
    while IFS= read -r bin; do
      [ -x "$bin" ] || continue
      if "$bin" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
        echo "$bin"
        return 0
      fi
    done < <(which -a "$cand" 2>/dev/null || true)
  done
  return 1
}

echo "[MiniSkydive] Bootstrapping local Python runtime into $VENV_DIR ..."
PYPI_FALLBACK="https://pypi.tuna.tsinghua.edu.cn/simple"

if ! command -v uv >/dev/null 2>&1 && ! find_python311 >/dev/null 2>&1; then
  echo "[MiniSkydive] No Python 3.11+ or uv found on system; installing local uv into $SUPPORT_DIR/bin ..."
  mkdir -p "$SUPPORT_DIR/bin"
  UV_INSTALL_DIR="$SUPPORT_DIR/bin" UV_NO_MODIFY_PATH=1 sh -c "$(curl -fsSL https://astral.sh/uv/install.sh)"
fi

if command -v uv >/dev/null 2>&1; then
  rm -rf "$VENV_DIR"
  uv venv --python 3.12 "$VENV_DIR" || uv venv "$VENV_DIR"
  uv pip install --python "$VENV_DIR/bin/python" "$TMP_BUILD" \
    || uv pip install --python "$VENV_DIR/bin/python" --index-url "$PYPI_FALLBACK" "$TMP_BUILD"
else
  PY_BIN="$(find_python311 || true)"
  if [ -z "$PY_BIN" ]; then
    echo "[MiniSkydive] ERROR: Python 3.11+ or uv is required on first launch." >&2
    exit 1
  fi
  rm -rf "$VENV_DIR"
  "$PY_BIN" -m venv "$VENV_DIR"
  "$VENV_DIR/bin/pip" install --upgrade pip \
    || "$VENV_DIR/bin/pip" install -i "$PYPI_FALLBACK" --upgrade pip
  "$VENV_DIR/bin/pip" install "$TMP_BUILD" \
    || "$VENV_DIR/bin/pip" install -i "$PYPI_FALLBACK" "$TMP_BUILD"
fi

if verify_venv; then
  date -u +"%Y-%m-%dT%H:%M:%SZ" > "$READY_STAMP"
  echo "[MiniSkydive] Runtime ready."
else
  echo "[MiniSkydive] ERROR: Runtime verification failed after install." >&2
  exit 1
fi
SETUP
chmod +x "$BACKEND_DIR/setup_runtime.sh"

# Re-sign the staged .app cleanly after adding Contents/Resources/backend
if [ -n "$SIGN_ID" ]; then
  codesign --force --deep --options runtime --timestamp --entitlements "$APP_DIR/Resources/MiniSkydive.entitlements" --sign "$SIGN_ID" "$DEST_APP"
else
  codesign --force --deep --entitlements "$APP_DIR/Resources/MiniSkydive.entitlements" --sign - "$DEST_APP"
fi
codesign --verify --strict "$DEST_APP"
plutil -lint "$DEST_APP/Contents/Info.plist" >/dev/null

# Standard macOS DMG layout: App + Applications symlink + Quick Start note
ln -s /Applications "$DMG_ROOT/Applications"

cat > "$DMG_ROOT/Quick Start.txt" <<'TXT'
MiniSkydive — Text and screen control (macOS 14+)
===========================================

1. Drag "MiniSkydive.app" into "Applications".
2. Launch MiniSkydive from Applications (first launch automatically prepares
   the local Python runtime inside ~/Library/Application Support/Skydive-Agent).
3. Grant macOS permissions when prompted:
   - Screen Recording
   - Accessibility
4. Click the Key icon on the Floating Bar (or open Settings -> API & Model)
   to configure your Vision Reasoning LLM API Key.

Shortcuts:
  Ctrl+Space  Toggle screen watch
  Opt+Space   Show / hide the floating bar
  Opt+D       Toggle on-screen Metal drawing mode
  Esc         Clear screen ink / stop current task
  Esc x 2     Pause 7x24 session
TXT

if [ -f "$APP_DIR/Resources/AppIcon.icns" ]; then
  cp "$APP_DIR/Resources/AppIcon.icns" "$DMG_ROOT/.VolumeIcon.icns"
  if command -v SetFile >/dev/null 2>&1; then
    SetFile -a C "$DMG_ROOT" || true
  fi
fi

echo "==> Step 3/4: Creating compressed UDZO disk image -> $DMG_PATH"
rm -f "$DMG_PATH"
hdiutil create \
  -volname "$VOL_NAME" \
  -srcfolder "$DMG_ROOT" \
  -ov \
  -format UDZO \
  -imagekey zlib-level=9 \
  "$DMG_PATH"

echo "==> Step 4/4: Verifying disk image integrity"
hdiutil verify "$DMG_PATH"
SIZE="$(du -h "$DMG_PATH" | awk '{print $1}')"
SHA="$(shasum -a 256 "$DMG_PATH" | awk '{print $1}')"
echo "==> DMG ready: $DMG_PATH ($SIZE)"
echo "    SHA-256: $SHA"
