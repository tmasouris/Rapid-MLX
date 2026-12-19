# Private build for Apple Silicon

This branch changes runtime behavior. The upstream README, translations,
help text and historical tests may still describe features that are disabled.
Do not use the upstream installer, release DMG or Homebrew rapid-mlx formula.

## Install from the fork

Use macOS 14 or newer, a recent Xcode or Command Line Tools, Git and uv.
Quit any previous Rapid-MLX app and stop any existing inference service first.
Build dependencies require internet access. In a fresh terminal:

```bash
git clone --branch feat/strip-telemetry --single-branch https://github.com/tmasouris/Rapid-MLX.git Rapid-MLX-private
cd Rapid-MLX-private
git log -1 --oneline
uv python install 3.12
unset RAPID_MLX_WHEEL RAPID_MLX_ENGINE_ROOT RAPID_MLX_SOURCE RAPID_SIDECAR_SCRIPT RAPID_SIDECAR_STAGE RAPID_BIN
export HOMEBREW_NO_ANALYTICS=1 DO_NOT_TRACK=1 HF_HUB_DISABLE_TELEMETRY=1
(cd apps/rapid-mac && SKIP_SIDECAR=0 bash scripts/build.sh)
mkdir -p "$HOME/Applications"
ditto "apps/rapid-mac/build/Rapid-MLX Desktop.app" "$HOME/Applications/Rapid-MLX Private.app"
uv tool install --python 3.12 --force .
uv tool update-shell
```

Open a new terminal. Check `type -a rapid-mlx` for older commands taking
precedence. Use the uv tool explicitly if necessary:

```bash
CLI="$(uv tool dir --bin)/rapid-mlx"
"$CLI" --version
"$CLI" ls
"$CLI" pull qwen3.5-4b-4bit
open "$HOME/Applications/Rapid-MLX Private.app"
```

The pull is optional and downloads several GB. Choose a model appropriate for
your memory. Use a fresh destination for each app build; do not merge an old
bundle into a new one. For updates, pull this branch with `git pull --ff-only`
from its checkout, review the changes, then repeat the build and install.

## Network behavior

- Reporting, identities, crash uploads, update checks and event storage are
  disabled. Compatibility symbols remain. Existing local files are not erased.
- Runtime policy permits local communication with the bundled engine. Model
  downloads use Hugging Face, not the vendor mirror. Pull before serving.
  The provider can see the requested repo, files, IP and HTTP headers.
- Desktop Settings > Tools: enable Agent Mode, then Web Search. Both are off
  on launch. Search sends a model-generated query to the selected provider;
  it may contain private conversation details. Turn Agent Mode off to revoke
  search. Requests already sent cannot be recalled. CLI web tools stay off.
- Sharing, community uploads, external connectors, remote media and tools that
  require online services are unsupported. Local resource and speed counters
  are distinct from reporting to a server.
- Python installs a process-wide audit hook on import, including in library
  usage. Use a dedicated environment. It is not an OS sandbox. Native code,
  subprocesses, WebKit, user-opened links, system services and third-party
  packages are not universally constrained by Python or URLSession policies.
  For a strict guarantee, enforce default-deny outbound rules with a host
  firewall for Desktop, both Python installations and their helpers. Allow
  loopback; grant provider access only during the corresponding operation.
  Verify with outbound logs on the destination Mac. Avoid untrusted model code.