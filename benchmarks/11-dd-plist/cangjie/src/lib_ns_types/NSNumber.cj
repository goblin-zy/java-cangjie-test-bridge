package dd_plist.lib_ns_types

import std.convert.*
import std.math.*
import std.unicode.*

public enum NumberType { | INTEGER | REAL | BOOLEAN }

public class NSNumber <: NSObject {
    private let _type: NumberType
    private let _long: Int64
    private let _double: Float64
    private let _bool: Bool

    public init(l: Int64) {
        _type = NumberType.INTEGER; _long = l; _double = Float64(l); _bool = l != 0
    }
    public init(d: Float64) {
        _type = NumberType.REAL
        if (d.isNaN() || d == 1.0 / 0.0 || d == -1.0 / 0.0) {
            _long = 0
        } else if (d >= 9223372036854775807.0) {
            _long = 9223372036854775807
        } else if (d <= -9223372036854775808.0) {
            _long = -9223372036854775807 - 1
        } else {
            _long = Int64(round(d))
        }
        _double = d; _bool = d != 0.0
    }
    public init(b: Bool) {
        _type = NumberType.BOOLEAN; _long = if (b) { 1 } else { 0 }; _double = Float64(_long); _bool = b
    }
    public init(text: String) {
        let t = text.trim()
        let lower = t.toLower()
        if (lower == "true" || lower == "yes") {
            _type = NumberType.BOOLEAN; _bool = true; _long = 1; _double = 1.0
        } else if (lower == "false" || lower == "no") {
            _type = NumberType.BOOLEAN; _bool = false; _long = 0; _double = 0.0
        } else if (lower == "nan") {
            _type = NumberType.REAL; _bool = false; _long = 0; _double = Float64.NaN
        } else if (lower == "+infinity") {
            _type = NumberType.REAL; _bool = false; _long = 0; _double = 1.0 / 0.0
        } else if (lower == "-infinity") {
            _type = NumberType.REAL; _bool = false; _long = 0; _double = -1.0 / 0.0
        } else {
            match (Int64.tryParse(t)) {
                case Some(l) =>
                    _type = NumberType.INTEGER; _long = l; _double = Float64(l); _bool = l != 0
                case None => match (Float64.tryParse(t)) {
                    case Some(d) =>
                        _type = NumberType.REAL; _double = d
                        if (d.isNaN() || d == 1.0 / 0.0 || d == -1.0 / 0.0) { _long = 0 }
                        else if (d >= 9223372036854775807.0) { _long = 9223372036854775807 }
                        else if (d <= -9223372036854775808.0) { _long = -9223372036854775807 - 1 }
                        else { _long = Int64(round(d)) }
                        _bool = d != 0.0
                    case None => throw PropertyListFormatException("Cannot parse as number: ${text}")
                }
            }
        }
    }
    private func _typeMatch(o: NumberType): Bool {
        match (_type) {
            case NumberType.INTEGER => match (o) {
                case NumberType.INTEGER => true
                case _ => false
            }
            case NumberType.REAL => match (o) {
                case NumberType.REAL => true
                case _ => false
            }
            case _ => match (o) {
                case NumberType.BOOLEAN => true
                case _ => false
            }
        }
    }
    public func isInteger(): Bool { _typeMatch(NumberType.INTEGER) }
    public func isReal(): Bool { _typeMatch(NumberType.REAL) }
    public func isBoolean(): Bool { _typeMatch(NumberType.BOOLEAN) }
    public func intValue(): Int64 {
        if (_typeMatch(NumberType.REAL) && (_double.isNaN() || _double == 1.0 / 0.0 || _double == -1.0 / 0.0)) {
            throw PropertyListFormatException("The NSNumber value is NaN or infinite and cannot be converted to an integer")
        }
        _long
    }
    public func doubleValue(): Float64 { _double }
    public func boolValue(): Bool {
        if (_typeMatch(NumberType.BOOLEAN)) { _bool } else { _double != 0.0 }
    }
    public func getType(): NumberType {
        _type
    }
    public override func cloneObj(): NSObject {
        match (_type) {
            case NumberType.INTEGER => NSNumber(_long)
            case NumberType.REAL => NSNumber(_double)
            case _ => NSNumber(_bool)
        }
    }
    public override func toString(): String {
        match (_type) {
        case NumberType.INTEGER => _long.toString()
        case NumberType.REAL => realToString(_double)
        case _ => _bool.toString()
    }

    }
    public override func equalsObj(other: ?NSObject): Bool {
        match (other) {
            case Some(o) => match (o as NSNumber) {
                case Some(n) =>
                    if (!_typeMatch(n._type)) { return false }
                    if (_typeMatch(NumberType.REAL)) {
                        // NaN 与 NaN 视为相等（按位比较）
                        _double.toBits() == n._double.toBits()
                    } else {
                        _long == n._long && _bool == n._bool
                    }
                case None => false
            }
            case None => false
        }
    }
    public override func hashCode(): Int64 { _long }
    public override operator func ==(rhs: NSObject): Bool { equalsObj(Some(rhs)) }
}