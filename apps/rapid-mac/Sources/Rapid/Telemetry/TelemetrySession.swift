@MainActor
enum TelemetrySession {
    static func foregroundUsed() async {}
    static func sendStartIfNeeded() async {}
    static func resetForTesting() {}
}
