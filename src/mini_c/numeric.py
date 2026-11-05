"""Numeric primitives reused by constant evaluation, optimization, and VM.

These functions raise Python numeric exceptions; phase boundaries translate them
into source-positioned compiler/runtime diagnostics when evaluating user code.
"""

import math
import struct


def int32(value: int) -> int:
    return ((value + 2**31) % 2**32) - 2**31


def divide_int32(left: int, right: int) -> int:
    if right == 0:
        raise ZeroDivisionError("Division by zero")
    quotient = abs(left) // abs(right)
    if (left < 0) != (right < 0):
        quotient = -quotient
    return int32(quotient)


def remainder_int32(left: int, right: int) -> int:
    return int32(left - divide_int32(left, right) * right)


def binary32(value: float) -> float:
    try:
        return struct.unpack("!f", struct.pack("!f", value))[0]
    except OverflowError:
        return math.copysign(math.inf, value)
