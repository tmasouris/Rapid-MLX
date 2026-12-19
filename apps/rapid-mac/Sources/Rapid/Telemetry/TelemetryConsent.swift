import Foundation

enum TelemetryConsent {
    static let disclosureRevision = 1
    static let defaultOnCutoff = "0.15.0"

    struct SharedConsent {
        let engine: Bool?
        let desktop: Bool?
        let noticeRevisionSeen: Int?
        let promptedVersion: String?
        var currentPolicyWasApplied: Bool { false }
    }

    struct DefaultPolicyResult: Equatable {
        let persisted: Bool
        let uploadAllowedThisRun: Bool
    }

    static func synchronizeExistingDecision(version: String = "") {}
    static func synchronizeExistingDecision(
        version: String, defaults: UserDefaults, telemetryDirectory: URL
    ) {}

    static func needsDefaultPolicyApplication(
        version: String = "", environment: [String: String] = [:],
        telemetryDirectory: URL = TelemetryIdentity.sharedTelemetryDirectory()
    ) -> Bool { false }

    static func applyDefaultPolicy(
        version: String = "", defaults: UserDefaults = .standard,
        environment: [String: String] = [:],
        telemetryDirectory: URL = TelemetryIdentity.sharedTelemetryDirectory()
    ) async -> DefaultPolicyResult {
        DefaultPolicyResult(persisted: false, uploadAllowedThisRun: false)
    }

    static func record(enabled: Bool, version: String = "") async -> Bool { false }
    static func record(
        enabled: Bool, version: String, defaults: UserDefaults, telemetryDirectory: URL
    ) async -> Bool { false }

    static func readSharedConsent(at url: URL) -> SharedConsent? { nil }
    static func hasExplicitlyDeclined(telemetryDirectory: URL) -> Bool { true }

    @discardableResult
    static func writeMergedConsent(
        updates: [String: Any], raiseNoticeRevisionTo revision: Int?,
        directory: URL, replaceUnreadable: Bool,
        customMerge: (([String: Any]) -> [String: Any]?)? = nil,
        setDirectoryPermissions: (FileManager, URL) throws -> Void = { _, _ in }
    ) -> Bool { false }
}
