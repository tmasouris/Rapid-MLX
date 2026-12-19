import Foundation

actor DesktopActivationReporter {
    typealias Kind = TelemetryEvent.Activation.Kind
    typealias Enabled = @Sendable () -> Bool
    typealias BuildEvent = @Sendable (Kind) -> TelemetryEvent
    typealias SendEvent = @Sendable (TelemetryEvent) async -> TelemetryClient.BatchDelivery

    static let shared = DesktopActivationReporter()

    init(
        isEnabled: @escaping Enabled = { TelemetryConfig.isEnabled },
        buildEvent: @escaping BuildEvent = { kind in
            TelemetryEvent.activation(
                version: TelemetryClient.currentVersion(),
                platform: TelemetryClient.currentPlatform(),
                kind: kind
            )
        },
        sendEvent: @escaping SendEvent = { event in
            await TelemetryClient().sendBatchDelivery([event])
        },
        markerDirectory: URL = TelemetryIdentity.sharedTelemetryDirectory()
    ) {}

    func report(_ kind: Kind) async {}
}
