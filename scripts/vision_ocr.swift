import Foundation
import AppKit
import Vision

func fail(_ message: String, code: Int32 = 1) -> Never {
    FileHandle.standardError.write((message + "\n").data(using: .utf8)!)
    exit(code)
}

let args = CommandLine.arguments
if args.count < 2 {
    fail("usage: vision_ocr <image-path> [recognition-level]")
}

let imageURL = URL(fileURLWithPath: args[1])
let levelArg = args.count >= 3 ? args[2] : "accurate"

let request = VNRecognizeTextRequest()
request.recognitionLevel = levelArg == "fast" ? .fast : .accurate
request.usesLanguageCorrection = ProcessInfo.processInfo.environment["LINE_SCRAPER_VISION_LANGUAGE_CORRECTION"] != "0"
if ProcessInfo.processInfo.environment["LINE_SCRAPER_VISION_AUTO_LANG"] != "1" {
    request.recognitionLanguages = ["zh-Hant", "en-US"]
}

guard let nsImage = NSImage(contentsOf: imageURL) else {
    fail("Could not read image: \(imageURL.path)")
}
var imageRect = CGRect(origin: .zero, size: nsImage.size)
guard let cgImage = nsImage.cgImage(forProposedRect: &imageRect, context: nil, hints: nil) else {
    fail("Could not create CGImage: \(imageURL.path)")
}

let handler = VNImageRequestHandler(cgImage: cgImage, orientation: .up, options: [:])
do {
    try handler.perform([request])
} catch {
    fail("Vision OCR failed: \(error)")
}

let observations = request.results ?? []
let lines = observations.compactMap { observation -> String? in
    guard let candidate = observation.topCandidates(1).first else {
        return nil
    }
    let text = candidate.string.trimmingCharacters(in: .whitespacesAndNewlines)
    return text.isEmpty ? nil : text
}

print(lines.joined(separator: "\n"))
