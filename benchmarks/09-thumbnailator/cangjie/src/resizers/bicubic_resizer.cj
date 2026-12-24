// Ported from coobird/Thumbnailator v0.4.21
// src/main/java/net/coobird/thumbnailator/resizers/BicubicResizer.java
//
// Upstream delegates to JDK Graphics2D (VALUE_INTERPOLATION_BICUBIC).
// This port implements the bicubic math directly (a = -0.5 kernel).

package thumbnail4cj.resizers

import thumbnail4cj.image.*

public class BicubicResizer <: AbstractResizer {
    public init() {
        super(Rendering.Bicubic)
    }

    protected override func resizeChecked(srcImage: Bitmap, destImage: Bitmap): Unit {
        let dw = destImage.width
        let dh = destImage.height
        var y = 0
        while (y < dh) {
            var x = 0
            while (x < dw) {
                destImage.setPixel(x, y, sampleBicubic(srcImage, dw, dh, x, y))
                x += 1
            }
            y += 1
        }
    }
}
