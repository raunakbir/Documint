import SwiftUI
import PDFKit

/// DocuMint Local for iOS & macOS — 100% on-device PDFKit processing.
@main
struct DocuMintAppleApp: App {
    var body: some Scene {
        WindowGroup {
            ContentView()
        }
    }
}

struct ContentView: View {
    @State private var statusMessage = "Ready — 100% Local On-Device Storage"
    @State private var selectedDocument: PDFDocument?

    var body: some View {
        VStack(spacing: 16) {
            Text("DocuMint Local (iOS & macOS)")
                .font(.title2.bold())
            Text("All PDFs stay on your device. Zero server or cloud uploads.")
                .font(.subheadline)
                .foregroundColor(.secondary)

            Button("Create Sample Local PDF") {
                createSampleLocalPDF()
            }
            .buttonStyle(.borderedProminent)

            Text(statusMessage)
                .font(.footnote)
                .padding()
        }
        .padding(24)
    }

    private func createSampleLocalPDF() {
        let doc = PDFDocument()
        let docsDir = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first!
        let outURL = docsDir.appendingPathComponent("DocuMint_Local.pdf")
        doc.write(to: outURL)
        statusMessage = "Saved locally to: \(outURL.lastPathComponent)"
    }
}
