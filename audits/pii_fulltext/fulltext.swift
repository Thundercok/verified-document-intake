// Full text of every page of a PDF, for the personal-data screen of VBCP-NumDate.
//
// Build: swiftc -O audits/pii_fulltext/fulltext.swift -o audits/pii_fulltext/work/fulltext
// Run:   fulltext [--dpi 200] [--jobs 6] < jobs.tsv >> pages.jsonl
//        Each line: doc id, TAB, PDF path.
//
// Per page: the PDFKit text layer if it looks like Vietnamese text; otherwise the page is rendered
// in memory and read by Apple Vision (vi-VT, accurate). A layer is rejected when it is short (a
// scan, or a scan with a stamp layer on top) or when too few letters carry Vietnamese diacritics
// (legacy TCVN3/VNI fonts extract as mojibake). One JSON line per page, written as soon as the
// document is done, so an interrupted run can be resumed by skipping finished doc ids.

import AppKit
import Foundation
import PDFKit
import Vision

struct Page: Encodable {
    let doc_id: String
    let page: Int
    let pages: Int
    let source: String  // layer | ocr | error
    let text: String
    let error: String?
}

var dpi: CGFloat = 200
var jobs = 6
var args = Array(CommandLine.arguments.dropFirst())
while !args.isEmpty {
    let a = args.removeFirst()
    if a == "--dpi", !args.isEmpty, let v = Double(args.removeFirst()) { dpi = CGFloat(v) }
    if a == "--jobs", !args.isEmpty, let v = Int(args.removeFirst()) { jobs = v }
}

var work: [(String, String)] = []
while let line = readLine() {
    let p = line.split(separator: "\t").map(String.init)
    if p.count == 2 { work.append((p[0], p[1])) }
}

let marked = Set("àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ")

func looksVietnamese(_ s: String) -> Bool {
    let letters = s.lowercased().filter { $0.isLetter }
    if letters.count < 200 { return false }
    let n = letters.filter { marked.contains($0) }.count
    return Double(n) / Double(letters.count) > 0.05
}

func ocr(_ page: PDFPage) -> (String, String?) {
    let box = page.bounds(for: .mediaBox)
    let s = dpi / 72
    let w = Int(box.width * s), h = Int(box.height * s)
    guard let ctx = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0,
                              space: CGColorSpaceCreateDeviceRGB(),
                              bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue) else { return ("", "no context") }
    ctx.setFillColor(CGColor(red: 1, green: 1, blue: 1, alpha: 1))
    ctx.fill(CGRect(x: 0, y: 0, width: w, height: h))
    ctx.scaleBy(x: s, y: s)
    page.draw(with: .mediaBox, to: ctx)
    guard let img = ctx.makeImage() else { return ("", "no image") }
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = true
    request.recognitionLanguages = ["vi-VT"]
    do {
        try VNImageRequestHandler(cgImage: img, options: [:]).perform([request])
    } catch {
        return ("", "\(error)")
    }
    let obs = (request.results ?? []).sorted {
        abs($0.boundingBox.midY - $1.boundingBox.midY) > 0.01
            ? $0.boundingBox.midY > $1.boundingBox.midY : $0.boundingBox.minX < $1.boundingBox.minX
    }
    return (obs.compactMap { $0.topCandidates(1).first?.string }.joined(separator: "\n"), nil)
}

func read(_ id: String, _ path: String) -> [Page] {
    guard let doc = PDFDocument(url: URL(fileURLWithPath: path)), doc.pageCount > 0 else {
        return [Page(doc_id: id, page: 0, pages: 0, source: "error", text: "", error: "cannot open")]
    }
    return (0..<doc.pageCount).map { i in
        autoreleasepool {
            let page = doc.page(at: i)!
            let layer = page.string ?? ""
            if looksVietnamese(layer) {
                return Page(doc_id: id, page: i + 1, pages: doc.pageCount, source: "layer", text: layer, error: nil)
            }
            let (text, err) = ocr(page)
            return Page(doc_id: id, page: i + 1, pages: doc.pageCount, source: err == nil ? "ocr" : "error",
                        text: text, error: err)
        }
    }
}

let lock = NSLock()
let encoder = JSONEncoder()
var next = 0
DispatchQueue.concurrentPerform(iterations: jobs) { _ in
    while true {
        lock.lock()
        let i = next
        next += 1
        lock.unlock()
        if i >= work.count { return }
        let pages = read(work[i].0, work[i].1)
        var out = Data()
        for p in pages {
            if let d = try? encoder.encode(p) { out.append(d); out.append(0x0A) }
        }
        lock.lock()
        FileHandle.standardOutput.write(out)
        lock.unlock()
    }
}
