// Ported from coobird/Thumbnailator v0.4.21
// src/main/java/net/coobird/thumbnailator/filters/ImageFilter.java
// + Pipeline.java

package thumbnail4cj.filters

import thumbnail4cj.image.*
import std.collection.*

/// upstream ImageFilter: Bitmap apply(Bitmap img).
public interface ImageFilter {
    func apply(img: Bitmap): Bitmap
}

/// upstream Pipeline: applies filters in insertion order.
public class Pipeline {
    private var filters: ArrayList<ImageFilter> = ArrayList<ImageFilter>()

    public init() {}

    public init(filters: ArrayList<ImageFilter>) {
        var i = 0
        while (i < filters.size) {
            this.filters.add(filters[i])
            i += 1
        }
    }

    public func addFilter(filter: ImageFilter): Unit {
        filters.add(filter)
    }

    public func getFilters(): ArrayList<ImageFilter> {
        filters
    }

    public func apply(img: Bitmap): Bitmap {
        var current = img
        var i = 0
        while (i < filters.size) {
            current = filters[i].apply(current)
            i += 1
        }
        current
    }

    public func clear(): Unit {
        filters.clear()
    }
}
