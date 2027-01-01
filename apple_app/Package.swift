// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "DocuMintApple",
    platforms: [.iOS(.v16), .macOS(.v13)],
    products: [
        .executable(name: "DocuMintApple", targets: ["DocuMintApple"])
    ],
    targets: [
        .executableTarget(name: "DocuMintApple", path: "Sources")
    ]
)
