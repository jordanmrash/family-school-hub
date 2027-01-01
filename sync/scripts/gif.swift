// Joins pictures into a looping GIF with the Mac's own tools: swift gif.swift frames.json out.gif
import Foundation
import ImageIO
import UniformTypeIdentifiers

struct Frame: Decodable { let path: String; let seconds: Double }
let frames = try JSONDecoder().decode([Frame].self, from: Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1])))
let out = CGImageDestinationCreateWithURL(URL(fileURLWithPath: CommandLine.arguments[2]) as CFURL, UTType.gif.identifier as CFString, frames.count, nil)!
CGImageDestinationSetProperties(out, [kCGImagePropertyGIFDictionary: [kCGImagePropertyGIFLoopCount: 0]] as CFDictionary)
for frame in frames {
    let source = CGImageSourceCreateWithURL(URL(fileURLWithPath: frame.path) as CFURL, nil)!
    CGImageDestinationAddImage(out, CGImageSourceCreateImageAtIndex(source, 0, nil)!,
                               [kCGImagePropertyGIFDictionary: [kCGImagePropertyGIFUnclampedDelayTime: frame.seconds, kCGImagePropertyGIFDelayTime: frame.seconds]] as CFDictionary)
}
if !CGImageDestinationFinalize(out) { exit(1) }
