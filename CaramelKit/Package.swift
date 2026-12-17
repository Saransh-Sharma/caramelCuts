// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "CaramelKit",
    platforms: [.iOS(.v17), .macOS(.v14)],
    products: [
        .library(name: "CaramelKit", targets: ["CaramelKit"]),
        .executable(name: "CaramelCLI", targets: ["CaramelCLI"]),
    ],
    dependencies: [
        .package(url: "https://github.com/ml-explore/mlx-swift.git", exact: "0.33.1"),
    ],
    targets: [
        .target(name: "CaramelKit", dependencies: [
            .product(name: "MLX", package: "mlx-swift"),
            .product(name: "MLXNN", package: "mlx-swift"),
        ], resources: [.copy("Resources/CaramelTables.safetensors")]),
        .executableTarget(name: "CaramelCLI", dependencies: ["CaramelKit"]),
        .testTarget(name: "CaramelKitTests", dependencies: ["CaramelKit"]),
    ]
)
