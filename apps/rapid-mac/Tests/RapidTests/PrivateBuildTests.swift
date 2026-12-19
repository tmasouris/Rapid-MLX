import XCTest
@testable import Rapid

final class PrivateBuildTests: XCTestCase {
    @MainActor
    func testSearchRequiresBothSwitchesAndFreshGrant() {
        let session = AgentSession()
        session.setSearchEnabled(true)
        XCTAssertFalse(session.searchEnabled)
        session.enabled = true
        XCTAssertFalse(session.searchEnabled)
        session.setSearchEnabled(true)
        let grant = session.searchGrant
        XCTAssertTrue(session.permitsSearch(grant: grant))
        session.enabled = false
        XCTAssertFalse(session.searchEnabled)
        session.enabled = true
        session.setSearchEnabled(true)
        XCTAssertFalse(session.permitsSearch(grant: grant))
    }
}