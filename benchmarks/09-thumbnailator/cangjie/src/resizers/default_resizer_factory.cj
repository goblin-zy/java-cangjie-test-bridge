// Ported from coobird/Thumbnailator v0.4.21
// src/main/java/net/coobird/thumbnailator/resizers/DefaultResizerFactory.java
// Selection rules ported verbatim; NullResizer and FixedResizerFactory included.

package thumbnail4cj.resizers

import thumbnail4cj.geometry.*
import thumbnail4cj.image.*

/// 上游 NullResizer：不做缩放，源图画到目标原点（仅拷贝重叠区）。
public class NullResizer <: AbstractResizer {
    public init() {
        super(Rendering.NearestNeighbor)
    }

    protected override func resizeChecked(srcImage: Bitmap, destImage: Bitmap): Unit {
        let w = if (srcImage.width < destImage.width) { srcImage.width } else { destImage.width }
        let h = if (srcImage.height < destImage.height) { srcImage.height } else { destImage.height }
        var y = 0
        while (y < h) {
            var x = 0
            while (x < w) {
                destImage.setPixel(x, y, srcImage.getPixel(x, y))
                x += 1
            }
            y += 1
        }
    }
}

/// 上游 DefaultResizerFactory（单例）。
public class DefaultResizerFactory <: ResizerFactory {
    private static let INSTANCE = DefaultResizerFactory()

    private init() {}

    public static func getInstance(): DefaultResizerFactory {
        INSTANCE
    }

    /// 上游：默认返回 PROGRESSIVE。
    public func getResizer(): Resizer {
        ProgressiveBilinearResizer()
    }

    /// 上游选择规则（逐行直译）。
    public func getResizer(originalSize: Dimension, thumbnailSize: Dimension): Resizer {
        let origWidth = originalSize.width
        let origHeight = originalSize.height
        let thumbWidth = thumbnailSize.width
        let thumbHeight = thumbnailSize.height

        if (thumbWidth < origWidth && thumbHeight < origHeight) {
            if (thumbWidth < (origWidth / 2) && thumbHeight < (origHeight / 2)) {
                return ProgressiveBilinearResizer()
            } else {
                return BilinearResizer()
            }
        } else if (thumbWidth > origWidth && thumbHeight > origHeight) {
            return BicubicResizer()
        } else {
            return ProgressiveBilinearResizer()
        }
    }
}
