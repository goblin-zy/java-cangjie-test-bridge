// Ported from coobird/Thumbnailator v0.4.21
// src/main/java/net/coobird/thumbnailator/ThumbnailParameter.java (subset)
// + builders/BufferedImageBuilder.java (fluent API)
// + Thumbnailator.java (entry) + name/Rename.java.
//
// Upstream splits these across several files with generic builders; the Cangjie
// port consolidates the builder into one concrete BitmapBuilder (see PORTING.md
// mapping decisions), keeping method names and validation semantics 1:1.

package thumbnail4cj

import thumbnail4cj.image.*
import thumbnail4cj.geometry.*
import thumbnail4cj.resizers.*
import thumbnail4cj.filters.*
import std.collection.*

/// upstream Rename.NO_CHANGE / PREFIX_DOT_THUMBNAIL / SUFFIX_HYPHEN_THUMBNAIL.
public class Rename {
    private let suffixStyle: Bool
    private let append: String
    private let prepend: String

    private init(suffixStyle: Bool, append: String, prepend: String) {
        this.suffixStyle = suffixStyle
        this.append = append
        this.prepend = prepend
    }

    /// upstream Rename.NO_CHANGE
    public static func noChange(): Rename {
        Rename(false, "", "")
    }

    /// upstream Rename.PREFIX_DOT_THUMBNAIL: thumbnail.xxx.jpg
    public static func prefixDotThumbnail(): Rename {
        Rename(false, "", "thumbnail.")
    }

    /// upstream Rename.SUFFIX_HYPHEN_THUMBNAIL: xxx-thumbnail.jpg
    public static func suffixHyphenThumbnail(): Rename {
        Rename(true, "-thumbnail", "")
    }

    /// upstream apply(...): applies the rename rule to a file name.
    public func apply(fileName: String): String {
        if (suffixStyle) {
            // insert before the extension
            var idx: Int64 = -1
            var i = fileName.size - 1
            while (i >= 0) {
                if (fileName[i] == b'.') {
                    idx = i
                    break
                }
                i -= 1
            }
            if (idx < 0) {
                return fileName + append
            }
            return fileName[..idx] + append + fileName[idx..]
        }
        // prefix style
        return prepend + fileName
    }
}

/// upstream ThumbnailParameter (functional subset used by the pipeline).
public class ThumbnailParameter {
    public let source: Bitmap
    public let sizeWidth: Int64
    public let sizeHeight: Int64
    public let keepAspectRatio: Bool
    public let outputQuality: Float64
    public let resizerFac: ResizerFactory
    public let filters: ArrayList<ImageFilter>

    public init(
        source: Bitmap,
        sizeWidth: Int64, sizeHeight: Int64, keepAspectRatio: Bool,
        outputQuality: Float64,
        resizerFac: ResizerFactory,
        filters: ArrayList<ImageFilter>
    ) {
        this.source = source
        this.sizeWidth = sizeWidth
        this.sizeHeight = sizeHeight
        this.keepAspectRatio = keepAspectRatio
        this.outputQuality = outputQuality
        this.resizerFac = resizerFac
        this.filters = filters
    }
}

/// upstream Thumbnails.Builder concretized for Bitmap; fluent API with
/// method names matching upstream (of/size/forceSize/keepAspectRatio/scale/
/// rotate/watermark/outputQuality/asBitmap).
public class BitmapBuilder {
    private var source: ?Bitmap = None
    private var sizeW: Int64 = 0
    private var sizeH: Int64 = 0
    private var keepAR: Bool = true
    private var scaleW: Float64 = 1.0
    private var scaleH: Float64 = 1.0
    private var usedScale: Bool = false
    private var rotateAngle: Float64 = 0.0
    private var usedRotate: Bool = false
    private var wmPos: ?Position = None
    private var wmImg: ?Bitmap = None
    private var wmOpacity: Float64 = 1.0
    private var flipH: Bool = false
    private var flipV: Bool = false
    private var quality: Float64 = 1.0
    private var resizerFactoryField: ResizerFactory = DefaultResizerFactory.getInstance()
    private var extraFilters: ArrayList<ImageFilter> = ArrayList<ImageFilter>()

    public init() {}

    /// upstream Thumbnails.of(...) with a Bitmap source.
    public static func of(img: Bitmap): BitmapBuilder {
        let b = BitmapBuilder()
        b.source = img
        b
    }

    /// upstream size(w, h): fits within w x h keeping aspect ratio.
    public func size(width: Int64, height: Int64): BitmapBuilder {
        if (width <= 0 || height <= 0) {
            throw IllegalArgumentException(
                "The size of the image must be greater than 0."
            )
        }
        this.sizeW = width
        this.sizeH = height
        this
    }

    /// upstream forceSize(w, h): size + keepAspectRatio(false).
    public func forceSize(width: Int64, height: Int64): BitmapBuilder {
        size(width, height)
        this.keepAR = false
        this
    }

    /// upstream keepAspectRatio(bool).
    public func keepAspectRatio(keep: Bool): BitmapBuilder {
        this.keepAR = keep
        this
    }

    /// upstream scale(factor).
    public func scale(factor: Float64): BitmapBuilder {
        scale(factor, factor)
    }

    /// upstream scale(w, h).
    public func scale(width: Float64, height: Float64): BitmapBuilder {
        if (width <= 0.0 || height <= 0.0) {
            throw IllegalArgumentException(
                "The scaling factor must be greater than 0."
            )
        }
        this.scaleW = width
        this.scaleH = height
        this.usedScale = true
        this
    }

    /// upstream rotate(angle): clockwise, degrees.
    public func rotate(angle: Float64): BitmapBuilder {
        this.rotateAngle = angle
        this.usedRotate = true
        this
    }

    /// upstream watermark(position, img, opacity).
    public func watermark(position: Position, img: Bitmap, opacity: Float64): BitmapBuilder {
        if (opacity < 0.0 || opacity > 1.0) {
            throw IllegalArgumentException(
                "The opacity must be between 0.0 and 1.0, inclusive."
            )
        }
        this.wmPos = position
        this.wmImg = img
        this.wmOpacity = opacity
        this
    }

    /// upstream flip via Flip filters, exposed as builder options.
    public func flip(horizontal: Bool, vertical: Bool): BitmapBuilder {
        this.flipH = horizontal
        this.flipV = vertical
        this
    }

    /// upstream outputQuality(0.0-1.0); honored by the JPG encoder in image4cj.
    public func outputQuality(quality: Float64): BitmapBuilder {
        if (quality < 0.0 || quality > 1.0) {
            throw IllegalArgumentException(
                "The quality must be between 0.0 and 1.0, inclusive."
            )
        }
        this.quality = quality
        this
    }

    /// upstream resizerFactory(...).
    public func resizerFactoryOpt(factory: ResizerFactory): BitmapBuilder {
        this.resizerFactoryField = factory
        this
    }

    /// upstream addFilter(...).
    public func addFilter(filter: ImageFilter): BitmapBuilder {
        extraFilters.add(filter)
        this
    }

    /// upstream asBufferedImage() -> asBitmap(): executes the pipeline.
    public func asBitmap(): Bitmap {
        let src = match (source) {
            case Some(s) => s
            case None => throw IllegalStateException("No source has been specified.")
        }

        var current = src

        // 1) resize (size takes precedence; upstream forbids both size and scale)
        if (sizeW > 0 && sizeH > 0) {
            if (usedScale) {
                throw IllegalStateException("Cannot specify both size and scale.")
            }
            var targetW = sizeW
            var targetH = sizeH
            if (keepAR) {
                // upstream fit-within math: min ratio, Java round
                let rw = Float64(sizeW) / Float64(current.width)
                let rh = Float64(sizeH) / Float64(current.height)
                let ratio = if (rw < rh) { rw } else { rh }
                targetW = Int64(Float64(current.width) * ratio + 0.5)
                targetH = Int64(Float64(current.height) * ratio + 0.5)
                if (targetW < 1) { targetW = 1 }
                if (targetH < 1) { targetH = 1 }
            }
            let resizer = resizerFactoryField.getResizer(
                Dimension(current.width, current.height),
                Dimension(targetW, targetH)
            )
            let dst = Bitmap(targetW, targetH)
            resizer.resize(current, dst)
            current = dst
        } else if (usedScale) {
            var targetW = Int64(Float64(current.width) * scaleW + 0.5)
            var targetH = Int64(Float64(current.height) * scaleH + 0.5)
            if (targetW < 1) { targetW = 1 }
            if (targetH < 1) { targetH = 1 }
            let resizer = resizerFactoryField.getResizer(
                Dimension(current.width, current.height),
                Dimension(targetW, targetH)
            )
            let dst = Bitmap(targetW, targetH)
            resizer.resize(current, dst)
            current = dst
        }

        // 2) rotate
        if (usedRotate) {
            current = Rotator(rotateAngle).apply(current)
        }

        // 3) flip
        if (flipH) {
            current = HorizontalFlip().apply(current)
        }
        if (flipV) {
            current = VerticalFlip().apply(current)
        }

        // 4) watermark
        if (let Some(pos) <- wmPos) {
            if (let Some(wm) <- wmImg) {
                current = Watermark(pos, wm, wmOpacity).apply(current)
            }
        }

        // 5) extra filters (upstream addFilter)
        var i = 0
        while (i < extraFilters.size) {
            current = extraFilters[i].apply(current)
            i += 1
        }

        current
    }

    /// output quality recorded (used by demo when encoding JPG).
    public func getOutputQuality(): Float64 {
        quality
    }
}

/// upstream Thumbnails static entry.
public class Thumbnails {
    private init() {}

    /// upstream Thumbnails.of(Bitmap).
    public static func of(img: Bitmap): BitmapBuilder {
        BitmapBuilder.of(img)
    }
}

/// upstream IllegalStateException mapped onto std Exception.
public class IllegalStateException <: Exception {
    public init(msg: String) {
        super(msg)
    }
}
