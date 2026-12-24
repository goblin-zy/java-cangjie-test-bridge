// Ported from coobird/Thumbnailator v0.4.21
// src/main/java/net/coobird/thumbnailator/resizers/ResizerFactory.java
// (interface ResizerFactory { Resizer getResizer(); Resizer getResizer(Dimension, Dimension); })

package thumbnail4cj.resizers

import thumbnail4cj.geometry.*

public interface ResizerFactory {
    func getResizer(): Resizer
    func getResizer(originalSize: Dimension, thumbnailSize: Dimension): Resizer
}
