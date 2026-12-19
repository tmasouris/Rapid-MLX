import Foundation

@main
struct CheckPrivateEngine {
    static func main() {
        let binary = Bundle.main.resourceURL!.appendingPathComponent("rapid-mlx/bin/rapid-mlx")
        let trusted = DesktopRuntimeTrust.authenticateUncached(binary)
        print("Bundled engine trusted: \(trusted)")
        if trusted != (CommandLine.arguments.count == 1) { exit(1) }
    }
}