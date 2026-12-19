import Foundation

enum TelemetryIdentity {
    static let optedOutPlaceholder = "00000000-0000-0000-0000-000000000000"

    static func clientID() -> String { optedOutPlaceholder }
    static func clientID(defaults: UserDefaults) -> String { optedOutPlaceholder }
    static func clientID(defaults: UserDefaults, sharedIDURL: URL?) -> String { optedOutPlaceholder }

    static func sharedTelemetryDirectory(
        environment: [String: String] = ProcessInfo.processInfo.environment
    ) -> URL {
        let home: URL
        if let raw = environment["HOME"], raw.hasPrefix("/") {
            home = URL(fileURLWithPath: raw, isDirectory: true)
        } else {
            home = FileManager.default.homeDirectoryForCurrentUser
        }
        return home.appendingPathComponent(".rapid-mlx", isDirectory: true)
    }

    static func sharedClientIDURL(
        environment: [String: String] = ProcessInfo.processInfo.environment
    ) -> URL {
        sharedTelemetryDirectory(environment: environment)
            .appendingPathComponent("telemetry-client-id", isDirectory: false)
    }

    static func persist(
        _ value: String, at url: URL,
        write: (Data, URL, Bool) throws -> Void = { _, _, _ in }
    ) -> String? { nil }
}
