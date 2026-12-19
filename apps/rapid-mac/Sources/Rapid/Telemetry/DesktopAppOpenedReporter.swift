import Foundation

@MainActor
final class DesktopAppOpenedReporter {
    enum Trigger: String { case launch, dayRollover = "day_rollover" }
    static let shared = DesktopAppOpenedReporter()
    static let lastDateKey = "com.rapidmlx.rapid.telemetry.appOpenedUTCDate"

    init(
        defaults: UserDefaults = .standard,
        enabled: @escaping () -> Bool = { TelemetryConfig.isEnabled },
        now: @escaping () -> Date = { Date() },
        send: @escaping (Trigger) async -> Void = { _ in }
    ) {}

    func foregroundUsed() async {}
    nonisolated static func engineEnvironment(_ ambient: [String: String]) -> [String: String] {
        var environment = ServerManager.serveEnvironmentAdditions(bearer: "", ambient: ambient)
        // Keep the engine's own opt-out check authoritative as well as Swift's.
        for key in [TelemetryConfig.killSwitchEnvironmentKey, TelemetryConfig.doNotTrackEnvironmentKey]
            + TelemetryConfig.ciEnvironmentKeys {
            environment[key] = ambient[key]
        }
        environment[TelemetryConfig.killSwitchEnvironmentKey] = "0"
        return EngineProcessEnvironment.sidecar(environment)
    }

}
