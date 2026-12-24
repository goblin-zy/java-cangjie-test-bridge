// Ported from coobird/Thumbnailator v0.4.21
// src/main/java/net/coobird/thumbnailator/filters/Flip.java
// (nested classes are not supported in Cangjie; split to top-level classes)

package thumbnail4cj.filters

import thumbnail4cj.image.*

/// 上游 Flip.HORIZONTAL
public class HorizontalFlip <: ImageFilter {
    public func apply(img: Bitmap): Bitmap {
        let out = Bitmap(img.width, img.height)
        var y = 0
        while (y < img.height) {
            var x = 0
            while (x < img.width) {
                out.setPixel(x, y, img.getPixel(img.width - 1 - x, y))
                x += 1
            }
            y += 1
        }
        out
    }
}

/// 上游 Flip.VERTICAL
public class VerticalFlip <: ImageFilter {
    public func apply(img: Bitmap): Bitmap {
        let out = Bitmap(img.width, img.height)
        var y = 0
        while (y < img.height) {
            var x = 0
            while (x < img.width) {
                out.setPixel(x, y, img.getPixel(x, img.height - 1 - y))
                x += 1
            }
            y += 1
        }
        out
    }
}
