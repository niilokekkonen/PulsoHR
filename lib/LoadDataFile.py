import os
import struct
def float_to_float16(value):
    f32 = struct.unpack('>I', struct.pack('>f', value))[0]

    sign = (f32 >> 31) & 0x1
    exp  = (f32 >> 23) & 0xFF
    frac = f32 & 0x7FFFFF

    if exp == 255:
        return (sign << 15) | (31 << 10) | (1 if frac else 0)

    exp16 = exp - 127 + 15

    if exp16 >= 31:
        return (sign << 15) | (31 << 10)

    if exp16 <= 0:
        if exp16 < -10:
            return (sign << 15)
        frac = (frac | 0x800000) >> (1 - exp16)
        return (sign << 15) | (frac >> 13)

    return (sign << 15) | (exp16 << 10) | (frac >> 13)

def float16_to_float(h):
    sign = (h >> 15) & 0x1
    exp  = (h >> 10) & 0x1F
    frac = h & 0x3FF

    if exp == 0:
        if frac == 0:
            return -0.0 if sign else 0.0
        exp = 1
        while (frac & 0x400) == 0:
            frac <<= 1
            exp -= 1
        frac &= 0x3FF
        exp = exp + (127 - 15)
        frac <<= 13

    elif exp == 31:
        return float('inf') if frac == 0 else float('nan')

    else:
        exp = exp + (127 - 15)
        frac <<= 13

    f32 = (sign << 31) | (exp << 23) | frac
    return struct.unpack('>f', struct.pack('>I', f32))[0]

def LoadDataFile(user, file):
    f = open(f"/users/{user}/{file}", "rb")
    data = bytearray(f.read())
    f.close()
    hr, readiness, age, stress_u, rmssd_u, pns_u, sns_u, sdnn_u = struct.unpack('>BBBHHHHH', data)
    stress = float16_to_float(stress_u)
    rmssd  = float16_to_float(rmssd_u)
    pns    = float16_to_float(pns_u)
    sns    = float16_to_float(sns_u)
    sdnn   = float16_to_float(sdnn_u)
    return hr, readiness, age, stress, rmssd, pns, sns, sdnn
        
def LoadDataFileList(user):
    list = os.listdir(f"/users/{user}")
    list.remove("conf")
    list.insert(0, "  <- Back  ")
    return list
            

def CreateDataFile(date, hr, readiness, age, stress, rmssd, pns, sns, sdnn, user):
    data = bytearray()
    data += struct.pack('B', hr)
    data += struct.pack('B', readiness)
    data += struct.pack('B', age)
    data += struct.pack('>H', float_to_float16(stress))
    data += struct.pack('>H', float_to_float16(rmssd))
    data += struct.pack('>H', float_to_float16(pns))
    data += struct.pack('>H', float_to_float16(sns))
    data += struct.pack('>H', float_to_float16(sdnn))
    f = open(f"/users/{user}/{date}", "wb")
    f.write(data)
    f.close()


     


