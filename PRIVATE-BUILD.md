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
bundle into a new one.

## Troubleshoot an unavailable engine

Desktop verifies its own bundled engine, not the CLI on your PATH. Check the
installed copy without loading a model:

```bash
APP="$HOME/Applications/Rapid-MLX Private.app"
test -x "$APP/Contents/Resources/rapid-mlx/bin/rapid-mlx" || echo "Missing or non-executable engine"
codesign --verify --deep --strict --verbose=2 "$APP"
```

If either check fails, quit Desktop, rebuild with `SKIP_SIDECAR=0` and install
to a fresh destination. Do not copy a CLI into the signed bundle. Older private
builds also rejected valid ad hoc signatures. Rebuild from the updated source
even if both checks pass on an affected build. From the repository root, run
`bash apps/rapid-mac/scripts/check-private-engine.sh` to test the trust policy
on a temporary fixture. It must accept the intact app and reject a replaced
engine, printing `true` then `false`.

## Merge upstream updates into the private branch

Run these commands from the repository root. `origin` is your fork;
`upstream` is the original project. A merge preserves your existing commits,
but even a conflict-free merge can introduce new reporting or network calls.
Review the result before committing, installing or pushing it.

### 1. Check the remotes

Run `git remote -v`. Confirm `origin` points to `tmasouris/Rapid-MLX`.
The single-branch clone above does not create `upstream`. Only if it is
missing, run this once:

```bash
git remote add upstream https://github.com/raullenchai/Rapid-MLX.git
```

### 2. Prepare a recoverable merge

Run `git status --short` first. Stop if it lists any files. Run each command
below in order, stopping on errors. The backup branch stays local.

```bash
git switch feat/strip-telemetry
git pull --ff-only origin feat/strip-telemetry
git fetch upstream main
git branch "backup/strip-telemetry-$(git rev-parse --short HEAD)-$(date +%Y%m%d-%H%M%S)"
git merge --no-ff --no-commit upstream/main
```

If Git says `Already up to date`, there is nothing to merge. Otherwise,
`--no-commit` pauses for review. To cancel before committing, run
`git merge --abort`. Do not reset your branch to `upstream/main`.

### 3. Resolve conflicts and verify privacy

Run `git status`. For conflicts, `ours` is the private branch and `theirs`
is upstream. Reconcile each file manually, keeping the privacy restrictions
while incorporating relevant fixes. Stage each resolution with `git add -- path/to/file`.
Do not accept either side wholesale. Review automatically merged files too:

```bash
git diff --cached --stat
git diff --cached --check
git diff --cached -G 'telemetry|analytics|posthog|https?://|URLSession|socket|web_search|[Uu]pdate[Cc]heck'
git diff --cached
```

Check new dependencies, startup hooks, subprocesses and packaging scripts
before running any updated code. Verify that reporting and updates stay off,
CLI networking stays local except for explicit pulls, and Desktop search still
requires both switches. The filtered diff is a shortcut, not a complete audit.

In a development checkout with the test dependencies installed, run:

```bash
uv run --no-sync pytest -q tests/test_private_build.py
swift build --package-path apps/rapid-mac
swift test --package-path apps/rapid-mac --filter PrivateBuildTests
```

The Swift tests require full Xcode. If checks fail or cannot run, resolve that
before publishing. Tests alone cannot establish that no new traffic exists;
check outbound logs with search off, during a pull, and with search enabled.

### 4. Publish the reviewed merge

```bash
git status
git commit -m "Merge upstream main and retain private network policy"
git push origin feat/strip-telemetry
```

If the push is rejected, fetch and review the fork's changes. Do not force-push.

## Update the installed app and CLI

If you just committed and pushed the reviewed merge, your checkout is already
current. Otherwise, start from a clean checkout and pull the latest reviewed
changes from your fork:

```bash
git switch feat/strip-telemetry
git pull --ff-only origin feat/strip-telemetry
git log -1 --oneline
```

Confirm the commit matches the reviewed fork head. Quit Desktop and stop the
old service, then repeat the build and install steps above starting at
`uv python install 3.12`. Pulling source does not update the installed app
or CLI. Keep the existing model cache.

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