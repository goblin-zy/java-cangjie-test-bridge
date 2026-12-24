// Ported from coobird/Thumbnailator v0.4.21
// src/main/java/net/coobird/thumbnailator/resizers/BilinearResizer.java
//
// Upstream delegates to JDK Graphics2D (VALUE_INTERPOLATION_BILINEAR).
// This port implements the bilinear math directly (see abstract_resizer.cj).

package thumbnail4cj.resizers

import thumbnail4cj.image.*

public class BilinearResizer <: AbstractResizer {
    public init() {
        super(Rendering.Bilinear)
    }

    protected override func resizeChecked(srcImage: Bitmap, destImage: Bitmap): Unit {
        resizeBilinearParallel(srcImage, destImage, workers())
    }
}
