package dd_plist

import dd_plist.lib_ns_types.*
import dd_plist.lib_xml_write.*
import dd_plist.lib_binary_write.*
import dd_plist.lib_ascii_write.*

extend NSObject {
    public func toXMLPropertyList(): String {
        nsObjectToXml(this)
    }

    public func toBinaryPropertyList(): Array<UInt8> {
        nsObjectToBinary(this)
    }

    public func toASCIIPropertyList(): String {
        ASCIIPropertyListWriter.write(this)
    }

    public func toGnuStepASCIIPropertyList(): String {
        ASCIIPropertyListWriter.write(this, gnuStep: true)
    }
}