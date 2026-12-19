import Foundation

enum TelemetryConfig {
    /// Schema version the Worker requires on every event.
    static let schemaVersion = 1

    /// UserDefaults mirror of the effective Desktop decision. The automatic
    /// default-on path stays off while the current policy revision is owed or
    /// its marker write failed; Settings records explicit true/false choices
    /// through the shared file.
    static let enabledKey = "com.rapidmlx.rapid.telemetry.enabled"

    /// UserDefaults key for the per-install ``client_id`` UUID.
    /// Legacy migration/fallback copy of the engine-shared ID. A
    /// `rapid-mlx telemetry reset` rotates it on the next opt-in.
    static let clientIDKey = "com.rapidmlx.rapid.telemetry.clientID"

    /// One-time migration markers. Once desktop state has been copied
    /// into the engine's shared files, a later missing file means the
    /// user ran `rapid-mlx telemetry reset` (or deleted it manually),
    /// not that desktop should resurrect the legacy value.
    static let sharedClientIDMigrationKey =
        "com.rapidmlx.rapid.telemetry.sharedClientIDMigrated"
    static let sharedConsentMigrationKey =
        "com.rapidmlx.rapid.telemetry.sharedConsentMigrated"

    /// Per-app-launch session UUID. Lives only for the process.
    static let sessionID = ""

    /// User-facing on/off check. Launch reconciliation installs the default-on
    /// value only after the current policy marker exists.
    static var isEnabled: Bool { false }

    /// Testable variant that reads the opt-out flag from an injected
    /// ``UserDefaults`` rather than the process-wide ``.standard``
    /// domain. Product code uses the ``isEnabled`` property (which
    /// resolves to ``.standard``); tests pass a private
    /// ``UserDefaults(suiteName:)`` so a parallel sibling test can't
    /// clear the shared key between this read and a matching write
    /// (issue #530 — flaky ``clientIDPersists`` under the parallel
    /// test pool).
    static func isEnabled(defaults: UserDefaults) -> Bool {
        isEnabled(defaults: defaults, environment: environment)
    }

    /// The environment the kill switch reads: the process environment,
    /// unless a task-local override is in effect. Product code never sets
    /// the override; the Desktop test target scopes it to each test (see
    /// ``PinnedTelemetryEnvironmentTrait``) so opt-in assertions do not
    /// depend on what the machine running them exported — CI exports
    /// ``RAPID_MLX_TELEMETRY=0`` for every job. A task-local is inherited by
    /// child tasks and invisible to unrelated tasks, so parallel tests can
    /// never observe each other's value.
    static var environment: [String: String] {
        environmentOverride ?? ProcessInfo.processInfo.environment
    }

    @TaskLocal static var environmentOverride: [String: String]?

    /// Full decision: the process-level kill switch wins over any stored
    /// consent; otherwise the user's recorded decision (default off).
    static func isEnabled(defaults: UserDefaults, environment: [String: String]) -> Bool {
        false
    }

    /// Name of the process-level kill switch shared with the engine
    /// (``rapid_mlx/telemetry/state.py`` reads the same variable).
    static let killSwitchEnvironmentKey = "RAPID_MLX_TELEMETRY"

    /// The cross-tool opt-out convention (https://consoledonottrack.com),
    /// honoured the way Orca and other desktop tools do: `1` / `true` means
    /// off, anything else is ignored rather than guessed.
    static let doNotTrackEnvironmentKey = "DO_NOT_TRACK"

    /// CI markers. Any of these set to a non-empty value means the process
    /// is a build machine, not a person: telemetry is off without asking.
    /// Same list as the engine and Orca; an empty value counts as unset.
    static let ciEnvironmentKeys = [
        "CI", "GITHUB_ACTIONS", "GITLAB_CI", "CIRCLECI", "TRAVIS",
        "BUILDKITE", "JENKINS_URL", "TEAMCITY_VERSION",
    ]

    /// ``RAPID_MLX_TELEMETRY=0`` (or ``false`` / ``no`` / ``off`` / empty),
    /// ``DO_NOT_TRACK=1``, or any CI marker disables telemetry for this
    /// process regardless of consent — the same switches the engine honours.
    /// CI exports the first so a Desktop launch on a build machine can never
    /// reach the production store. A truthy ``RAPID_MLX_TELEMETRY`` is
    /// deliberately ignored: nothing can force telemetry ON past the user's
    /// decision, it only leaves the consent logic in charge.
    static func killSwitchActive(environment: [String: String]) -> Bool {
        killSwitchReason(environment: environment) != nil
    }

    /// Why the environment forces telemetry off, or nil when it does not.
    /// Checked in the engine's order: the explicit switch, then
    /// ``DO_NOT_TRACK``, then the CI markers.
    static func killSwitchReason(environment: [String: String]) -> String? {
        if let raw = environment[killSwitchEnvironmentKey] {
            let value = raw.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
            if ["0", "false", "no", "off", ""].contains(value) {
                return "\(killSwitchEnvironmentKey)=\(raw)"
            }
        }
        if let raw = environment[doNotTrackEnvironmentKey] {
            let value = raw.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
            if ["1", "true"].contains(value) {
                return "\(doNotTrackEnvironmentKey)=\(raw)"
            }
        }
        for key in ciEnvironmentKeys where !(environment[key] ?? "").isEmpty {
            return "ci (\(key) is set)"
        }
        return "Disabled in this build"
    }
}
