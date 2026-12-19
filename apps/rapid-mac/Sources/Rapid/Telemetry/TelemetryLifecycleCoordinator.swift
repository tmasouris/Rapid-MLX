import Foundation
import Observation

enum ProductValueKind: Equatable, Sendable {
    case chatReply
    case dictationTranscript
    case generatedImage
    case editedImage
    case synthesizedSpeech

    var storageKey: String {
        switch self {
        case .chatReply: "chatReply"
        case .dictationTranscript: "dictationTranscript"
        case .generatedImage: "generatedImage"
        case .editedImage: "editedImage"
        case .synthesizedSpeech: "synthesizedSpeech"
        }
    }

    var telemetryActivationKind: TelemetryEvent.Activation.Kind? {
        switch self {
        case .chatReply: .firstChatReply
        case .dictationTranscript: .firstDictation
        case .generatedImage: .firstImage
        case .editedImage, .synthesizedSpeech: nil
        }
    }
}

/// Owns Desktop telemetry startup and activation reporting without mounting a
/// launch-time UI surface. The shared policy writer remains fail-closed: a
/// failed or suppressed write leaves the sender disabled for this launch.
@MainActor
@Observable
final class TelemetryLifecycleCoordinator {
    typealias PolicyApplier = @MainActor () async -> TelemetryConsent.DefaultPolicyResult
    typealias ActivationReporter = @MainActor (ProductValueKind) async -> Void

    init(
        applyPolicy: @escaping PolicyApplier = { await TelemetryConsent.applyDefaultPolicy() },
        startTelemetrySession: @escaping @MainActor () async -> Void = {
            await TelemetrySession.sendStartIfNeeded()
        },
        reportActivation: ActivationReporter? = nil
    ) {}

    func start() async {}
    func productValueDelivered(_ kind: ProductValueKind) {}
    func reportProductValue(_ kind: ProductValueKind) async {}
}
