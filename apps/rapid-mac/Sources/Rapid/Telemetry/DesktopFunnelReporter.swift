import Darwin
import Foundation

/// Sends identifier-free, aggregate milestones for the Desktop first-run
/// funnel. The wire body is deliberately limited to app version + a closed
/// milestone enum, with an optional closed failure cause, reply-time bucket,
/// and download source;
/// no telemetry identity is read or created.
actor DesktopFunnelReporter {
    struct FlowToken: Hashable, Sendable {
        let id: UUID
    }

    enum Milestone: String, CaseIterable, Sendable {
        case onboardingShown = "onboarding_shown"
        case modelDownloadStarted = "model_download_started"
        case modelDownloadCompleted = "model_download_completed"
        case modelDownloadFailed = "model_download_failed"
        case engineReady = "engine_ready"
        case engineStartFailed = "engine_start_failed"
        case firstChatReply = "first_chat_reply"
        case setupResumed = "setup_resumed"
        case modelChoiceShown = "model_choice_shown"
        case catalogLoadFailed = "catalog_load_failed"
        case downloadReviewShown = "download_review_shown"
        case onboardingSkipped = "onboarding_skipped"
        case intentChat = "intent_chat"
        case intentAgents = "intent_agents"
    }

    nonisolated enum DownloadFailureCause: String, CaseIterable, Sendable, Equatable {
        case network, diskFull = "disk_full", sourceUnavailable = "source_unavailable"
        case notFound = "not_found", integrity, other
    }

    nonisolated enum DownloadSourceTag: String, CaseIterable, Sendable, Equatable {
        case huggingface, mirror

        init(_ source: DownloadManager.DownloadSource) {
            switch source {
            case .mirror: self = .mirror
            case .huggingFace: self = .huggingface
            }
        }
    }

    nonisolated enum EngineStartFailureCause: String, CaseIterable, Sendable, Equatable {
        case outOfMemory = "out_of_memory", modelLoadFailed = "model_load_failed"
        case engineNotRunning = "engine_not_running", other
    }

    nonisolated enum FailureDetail: Sendable, Equatable {
        case download(DownloadFailureCause, source: DownloadSourceTag?)
        case engine(EngineStartFailureCause)
    }

    nonisolated enum FirstReplyBucket: String, CaseIterable, Sendable {
        case lt3m = "lt_3m", threeToTenMinutes = "3_10m"
        case tenToSixtyMinutes = "10_60m", oneToTwentyFourHours = "1_24h"
        case gt24h = "gt_24h"
    }

    typealias MarkerDate = @Sendable (URL) -> Date?
    typealias Now = @Sendable () -> Date
    typealias Enabled = @Sendable () -> Bool
    typealias Send = @Sendable (URLRequest) async -> Void
    typealias ClaimMarker = @Sendable (URL) -> Bool

    static let shared = DesktopFunnelReporter()
    nonisolated static let endpoint = URL(string: "https://rapidmlx.com/api/desktop-funnel")!
    nonisolated static let productionBundleIdentifier = "com.rapidmlx.rapid"
    nonisolated static let releaseBuildInfoKey = "RapidDesktopFunnelReleaseBuild"
    nonisolated static let maxBodyBytes = 256
    nonisolated static let cohortMarkerName = "desktop_funnel_cohort"

    init(
        isEnabled: @escaping Enabled = { false },
        send: @escaping Send = { _ in },
        markerDirectory: URL = TelemetryIdentity.sharedTelemetryDirectory(),
        version: String = TelemetryClient.currentVersion(),
        claimMarker: ClaimMarker? = nil,
        markerDate: @escaping MarkerDate = DesktopFunnelReporter.enrollmentDate,
        now: @escaping Now = { Date() }
    ) {}

    nonisolated static func enqueue(
        _ milestone: Milestone, detail: FailureDetail? = nil, flowToken: FlowToken? = nil
    ) {}

    nonisolated static func latchProcessOptOut() {}
    nonisolated static func resetProcessStateForTesting() {}

    nonisolated static func beginFirstRunFlow(
        isFirstRun: Bool, markerDirectory: URL = TelemetryIdentity.sharedTelemetryDirectory()
    ) -> FlowToken? { nil }

    nonisolated static func resumeFirstRunFlow(
        isSetupUnfinished: Bool, markerDirectory: URL = TelemetryIdentity.sharedTelemetryDirectory()
    ) -> FlowToken? { nil }

    @discardableResult
    nonisolated static func armOnboardingEngineAttempt(alias: String, flowToken: FlowToken?) -> UUID? { nil }
    nonisolated static func disarmOnboardingEngineAttempt(_ token: UUID) {}
    nonisolated static func retainOnboardingEngineAttempt(_ token: UUID) {}
    nonisolated static func releaseOnboardingEngineAttempt(_ token: UUID) {}
    nonisolated static func enqueueEngineOutcomeIfArmed(
        _ milestone: Milestone, alias: String, engineCause: EngineStartFailureCause? = nil
    ) {}
    nonisolated static func enqueueOnboardingShown(flowToken: FlowToken) {}
    func beginFirstRunFlow(isFirstRun: Bool) -> FlowToken? { nil }
    func report(_ milestone: Milestone, detail: FailureDetail? = nil, flowToken: FlowToken? = nil) async {}

    nonisolated static func request(
        version: String,
        milestone: Milestone,
        detail: FailureDetail? = nil,
        firstReplyBucket: FirstReplyBucket? = nil
    ) -> URLRequest? {
        struct Payload: Encodable {
            let v: String
            let m: String
            let k: String?
            let s: String?
        }

        let cause: String?
        let source: String?
        switch milestone {
        case .modelDownloadFailed:
            if case let .download(value, tag) = detail {
                cause = value.rawValue
                source = tag?.rawValue
            } else {
                cause = "other"
                source = nil
            }
        case .engineStartFailed:
            if case let .engine(value) = detail { cause = value.rawValue } else { cause = "other" }
            source = nil
        case .firstChatReply:
            cause = firstReplyBucket?.rawValue
            source = nil
        default:
            cause = nil
            source = nil
        }
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.sortedKeys]
        guard let body = try? encoder.encode(Payload(v: version, m: milestone.rawValue, k: cause, s: source)),
              body.count <= maxBodyBytes else {
            return nil
        }
        var request = URLRequest(url: endpoint)
        request.httpMethod = "POST"
        request.timeoutInterval = 3
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue("Rapid-Desktop/\(version)", forHTTPHeaderField: "User-Agent")
        request.httpBody = body
        return request
    }

    /// Only this closed bucket leaves the device; the marker's date stays local.
    nonisolated static func firstReplyBucket(enrolledAt: Date?, now: Date) -> FirstReplyBucket? {
        guard let enrolledAt else { return nil }
        let elapsed = now.timeIntervalSince(enrolledAt)
        guard elapsed.isFinite else { return nil }
        switch elapsed {
        case ..<180: return .lt3m
        case ..<600: return .threeToTenMinutes
        case ..<3_600: return .tenToSixtyMinutes
        case ..<86_400: return .oneToTwentyFourHours
        default: return .gt24h
        }
    }

    nonisolated static func enrollmentDate(at marker: URL) -> Date? {
        guard let attributes = try? FileManager.default.attributesOfItem(atPath: marker.path) else {
            return nil
        }
        return (attributes[.creationDate] as? Date) ?? (attributes[.modificationDate] as? Date)
    }

    /// Pure gate used by the production resolver and exhaustive unit tests.
    /// `telemetryDeclined == false` includes both undecided and opted-in users.
    nonisolated static func gatesAllowSending(
        telemetryDeclined: Bool,
        updateChecksEnabled: Bool,
        environment: [String: String],
        bundleIdentifier: String?,
        releaseBuild: Bool
    ) -> Bool {
        guard !telemetryDeclined,
              updateChecksEnabled,
              !TelemetryConfig.killSwitchActive(environment: environment),
              !isTestOrHarness(environment: environment),
              bundleIdentifier == productionBundleIdentifier,
              releaseBuild else {
            return false
        }
        return true
    }

    nonisolated static func isTestOrHarness(environment: [String: String]) -> Bool {
        let exactKeys = [
            "XCTestConfigurationFilePath",
            "XCTestBundlePath",
            "XCInjectBundle",
            "XCInjectBundleInto",
        ]
        if exactKeys.contains(where: { !(environment[$0] ?? "").isEmpty }) {
            return true
        }
        let prefixes = ["RAPID_GUI_", "RAPID_DEV_", "RAPID_XCUI_", "RAPID_SIMULATED_"]
        return environment.contains { key, value in
            !value.isEmpty && prefixes.contains(where: key.hasPrefix)
        }
    }

}

final class DesktopFunnelProcessState: Sendable {
    var allowsSending: Bool { false }
    func latchOptOut() {}
    func enrollFlow(cohortPath: String, claim: () -> Bool) -> DesktopFunnelReporter.FlowToken? { nil }
    func contains(_ token: DesktopFunnelReporter.FlowToken) -> Bool { false }
    func matches(_ token: DesktopFunnelReporter.FlowToken, cohortPath: String) -> Bool { false }
    func reset() {}
}

final class DesktopFunnelEngineAttemptGate: Sendable {
    @discardableResult
    func arm(alias: String, flowToken: DesktopFunnelReporter.FlowToken) -> UUID {
        UUID(uuidString: TelemetryIdentity.optedOutPlaceholder)!
    }
    func disarm(token: UUID) {}
    func retain(token: UUID) {}
    func release(token: UUID) {}
    func consume(milestone: DesktopFunnelReporter.Milestone, alias: String) -> DesktopFunnelReporter.FlowToken? { nil }
}
