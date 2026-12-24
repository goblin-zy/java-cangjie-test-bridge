package dd_plist.lib_binary_write
import std.collection.*

import dd_plist.lib_ns_types.*
import std.core.*
import std.math.*

func function_name_lambdai_14_5(obj: NSObject, objects: ArrayList < NSObject >): Unit {
    for(i in 0 .. objects.size) {
        if(objects[i] == obj) {
            return
        }
    }
    objects.add(obj)
    match(obj) {
        case arr: NSArray => for(e in arr.getArray()) {
            function_name_lambdai_14_5(e, objects)
        }
        case set: NSSet => for(e in set.allObjects()) {
            function_name_lambdai_14_5(e, objects)
        }
        case dict: NSDictionary => for(key in dict.allKeys()) {
            let keyObj = NSString(key)
            function_name_lambdai_14_5(keyObj, objects)
            match(dict.objectForKey(key)) {
                case Some(value) => function_name_lambdai_14_5(value, objects)
                case None =>()
            }
        }
        case _ =>()
    }
}

public func assignId(obj: NSObject, objects: ArrayList < NSObject >): Unit {
    return function_name_lambdai_14_5(obj, objects)
}