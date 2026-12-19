import Darwin
import Foundation

enum CrashReporter {
    static let markerDirectory = ApplicationSupportLocator.applicationSupportRoot()
        .appendingPathComponent("crash-markers", isDirectory: true)

    static func install() {}
    static func _resetForTesting() {}
    static var _state: SignalStateSnapshot {
        SignalStateSnapshot(
            installed: false, markerPath: nil, detailedFlagValue: 0,
            sigabrtLen: 0, sigsegvLen: 0, sigbusLen: 0, sigillLen: 0, sigfpeLen: 0
        )
    }

    struct SignalStateSnapshot {
        let installed: Bool
        let markerPath: String?
        let detailedFlagValue: sig_atomic_t
        let sigabrtLen: Int
        let sigsegvLen: Int
        let sigbusLen: Int
        let sigillLen: Int
        let sigfpeLen: Int
    }

    static func recordCleanShutdown() {}
    static func markDetailedMarkerWritten() {}
    static func flushPendingCrashReports() async {}
    static func discardPendingCrashReports() {}

}

/// Disk shape of a per-launch marker. Written on launch with
/// ``error_type == "unclean_shutdown"`` and overwritten by an
/// exception or signal handler if those fire first. Hoisted to
/// fileprivate so the ``@convention(c)`` exception hook below can
/// reference it without re-declaring the struct.
struct CrashMarker: Codable {
    var session_id: String
    var version: String
    var error_type: String
    var error_message: String
    var stack_frames: [String]?
    var context: String?
}
