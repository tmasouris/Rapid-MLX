import Observation

@MainActor
@Observable
final class AgentSession {
    var enabled = false {
        didSet {
            if !enabled { setSearchEnabled(false) }
        }
    }
    private(set) var searchEnabled = false
    private(set) var searchGrant: UInt64 = 0

    func setSearchEnabled(_ value: Bool) {
        let allowed = enabled && value
        guard allowed != searchEnabled else { return }
        searchEnabled = allowed
        searchGrant &+= 1
    }

    func permitsSearch(grant: UInt64) -> Bool {
        enabled && searchEnabled && grant == searchGrant
    }
}