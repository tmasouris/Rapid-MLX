import Foundation

enum LocalNetwork {
    static let session = URLSession(configuration: configuration())

    static func configuration() -> URLSessionConfiguration {
        let config = URLSessionConfiguration.ephemeral
        config.connectionProxyDictionary = [:]
        config.protocolClasses = [RejectExternalRequest.self] + (config.protocolClasses ?? [])
        return config
    }
}

private final class RejectExternalRequest: URLProtocol, @unchecked Sendable {
    override class func canInit(with request: URLRequest) -> Bool {
        guard let url = request.url, url.scheme == "http", let host = url.host else { return true }
        return !["127.0.0.1", "localhost", "::1", "[::1]"].contains(host)
    }

    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        client?.urlProtocol(self, didFailWithError: URLError(.notConnectedToInternet))
    }

    override func stopLoading() {}
}