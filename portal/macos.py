"""One start-up fix for macOS.

AppKit treats a script's own path as a document to open at launch, and Qt 5's handler for
that reads its argument list through a stale pointer and crashes on current macOS. This
sets the AppKit default that turns the behaviour off, for this process only.
"""
import ctypes
import ctypes.util
import sys


def ignore_launch_arguments():
    if sys.platform != "darwin":
        return
    objc = ctypes.CDLL(ctypes.util.find_library("objc"))
    ctypes.CDLL("/System/Library/Frameworks/Foundation.framework/Foundation")
    pointer, text = ctypes.c_void_p, ctypes.c_char_p
    for lookup in (objc.objc_getClass, objc.sel_registerName):
        lookup.restype, lookup.argtypes = pointer, [text]

    def send(target, selector, *args, types=()):
        call = ctypes.CFUNCTYPE(pointer, pointer, pointer, *types)(("objc_msgSend", objc))
        return call(target, objc.sel_registerName(selector), *args)

    def string(value):
        return send(objc.objc_getClass(b"NSString"), b"stringWithUTF8String:", value, types=(text,))

    defaults = send(objc.objc_getClass(b"NSUserDefaults"), b"standardUserDefaults")
    values = send(objc.objc_getClass(b"NSDictionary"), b"dictionaryWithObject:forKey:",
                  string(b"NO"), string(b"NSTreatUnknownArgumentsAsOpen"), types=(pointer, pointer))
    send(defaults, b"registerDefaults:", values, types=(pointer,))
