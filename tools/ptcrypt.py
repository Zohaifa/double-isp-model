"""Pure-Python Cisco Packet Tracer (.pkt/.pka, PT >= 7) encoder/decoder.

Format (per the public pka2xml research):
  file  = reverse-obfuscate( Twofish-EAX( xor-obfuscate( qCompress(xml) ) ) )
  key = 16 x 0x89, iv/nonce = 16 x 0x10, 16-byte EAX tag appended.
"""
import struct, sys, zlib

# ---------------------------------------------------------------- Twofish
_Q0T = [[0x8,0x1,0x7,0xD,0x6,0xF,0x3,0x2,0x0,0xB,0x5,0x9,0xE,0xC,0xA,0x4],
        [0xE,0xC,0xB,0x8,0x1,0x2,0x3,0x5,0xF,0x4,0xA,0x6,0x7,0x0,0x9,0xD],
        [0xB,0xA,0x5,0xE,0x6,0xD,0x9,0x0,0xC,0x8,0xF,0x3,0x2,0x4,0x7,0x1],
        [0xD,0x7,0xF,0x4,0x1,0x2,0x6,0xE,0x9,0xB,0x3,0x0,0x8,0x5,0xC,0xA]]
_Q1T = [[0x2,0x8,0xB,0xD,0xF,0x7,0x6,0xE,0x3,0x1,0x9,0x4,0x0,0xA,0xC,0x5],
        [0x1,0xE,0x2,0xB,0x4,0xC,0x3,0x7,0x6,0xD,0xA,0x5,0xF,0x9,0x0,0x8],
        [0x4,0xC,0x7,0x5,0x1,0x6,0x9,0xA,0x0,0xE,0xD,0x8,0x2,0xB,0x3,0xF],
        [0xB,0x9,0x5,0x1,0xC,0x3,0xD,0xE,0x6,0x4,0x7,0xF,0x2,0x0,0x8,0xA]]


def _ror4(x, n):
    return ((x >> n) | (x << (4 - n))) & 0xF


def _mkq(t):
    out = []
    for x in range(256):
        a0, b0 = x >> 4, x & 0xF
        a1 = a0 ^ b0
        b1 = a0 ^ _ror4(b0, 1) ^ ((8 * a0) & 0xF)
        a2, b2 = t[0][a1], t[1][b1]
        a3 = a2 ^ b2
        b3 = a2 ^ _ror4(b2, 1) ^ ((8 * a2) & 0xF)
        a4, b4 = t[2][a3], t[3][b3]
        out.append((b4 << 4) | a4)
    return out


Q0, Q1 = _mkq(_Q0T), _mkq(_Q1T)


def _gfmul(a, b, poly):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a <<= 1
        if a & 0x100:
            a ^= poly
        b >>= 1
    return r


MDS = [[0x01, 0xEF, 0x5B, 0x5B], [0x5B, 0xEF, 0xEF, 0x01],
       [0xEF, 0x5B, 0x01, 0xEF], [0xEF, 0x01, 0xEF, 0x5B]]
RS = [[0x01, 0xA4, 0x55, 0x87, 0x5A, 0x58, 0xDB, 0x9E],
      [0xA4, 0x56, 0x82, 0xF3, 0x1E, 0xC6, 0x68, 0xE5],
      [0x02, 0xA1, 0xFC, 0xC1, 0x47, 0xAE, 0x3D, 0x19],
      [0xA4, 0x55, 0x87, 0x5A, 0x58, 0xDB, 0x9E, 0x03]]
M32 = 0xFFFFFFFF


def _rol(x, n):
    return ((x << n) | (x >> (32 - n))) & M32


def _ror(x, n):
    return ((x >> n) | (x << (32 - n))) & M32


def _mds(y):
    z = 0
    for i in range(4):
        v = 0
        for j in range(4):
            v ^= _gfmul(MDS[i][j], y[j], 0x169)
        z |= v << (8 * i)
    return z


def _sbox_bytes(x, L):
    """q-chain part of h() for a 128-bit key (k=2). x: list of 4 bytes."""
    l0 = L[0].to_bytes(4, 'little')
    l1 = L[1].to_bytes(4, 'little')
    return [Q1[Q0[Q0[x[0]] ^ l1[0]] ^ l0[0]],
            Q0[Q0[Q1[x[1]] ^ l1[1]] ^ l0[1]],
            Q1[Q1[Q0[x[2]] ^ l1[2]] ^ l0[2]],
            Q0[Q1[Q1[x[3]] ^ l1[3]] ^ l0[3]]]


def _h(X, L):
    return _mds(_sbox_bytes(list(X.to_bytes(4, 'little')), L))


class Twofish128:
    def __init__(self, key):
        assert len(key) == 16
        M = struct.unpack('<4I', key)
        Me, Mo = [M[0], M[2]], [M[1], M[3]]
        S = []
        for i in range(2):
            kb = key[8 * i:8 * i + 8]
            s = bytes(_xorsum(RS[r], kb) for r in range(4))
            S.append(int.from_bytes(s, 'little'))
        S = [S[1], S[0]]
        rho = 0x01010101
        self.K = []
        for i in range(20):
            A = _h((2 * i * rho) & M32, Me)
            B = _rol(_h(((2 * i + 1) * rho) & M32, Mo), 8)
            self.K.append((A + B) & M32)
            self.K.append(_rol((A + 2 * B) & M32, 9))
        # key-dependent full tables: g(X) = T0[b0]^T1[b1]^T2[b2]^T3[b3]
        self.T = [[0] * 256 for _ in range(4)]
        for x in range(256):
            for pos in range(4):
                xs = [0, 0, 0, 0]
                xs[pos] = x
                # Each sbox only depends on its own byte, so compute that byte
                y = _sbox_bytes([x, x, x, x], S)[pos]
                v = 0
                for i in range(4):
                    v |= _gfmul(MDS[i][pos], y, 0x169) << (8 * i)
                self.T[pos][x] = v

    def _g(self, X):
        T = self.T
        return T[0][X & 255] ^ T[1][(X >> 8) & 255] ^ T[2][(X >> 16) & 255] ^ T[3][X >> 24]

    def encrypt_block(self, blk):
        K = self.K
        r0, r1, r2, r3 = struct.unpack('<4I', blk)
        r0 ^= K[0]; r1 ^= K[1]; r2 ^= K[2]; r3 ^= K[3]
        g = self._g
        for r in range(16):
            t0 = g(r0)
            t1 = g(_rol(r1, 8))
            f0 = (t0 + t1 + K[2 * r + 8]) & M32
            f1 = (t0 + 2 * t1 + K[2 * r + 9]) & M32
            n2 = _ror(r2 ^ f0, 1)
            n3 = _rol(r3, 1) ^ f1
            r0, r1, r2, r3 = n2, n3, r0, r1
        return struct.pack('<4I', r2 ^ K[4], r3 ^ K[5], r0 ^ K[6], r1 ^ K[7])


def _xorsum(row, kb):
    v = 0
    for j in range(8):
        v ^= _gfmul(row[j], kb[j], 0x14D)
    return v


# ---------------------------------------------------------------- EAX
def _xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))


def _dbl(b):
    n = int.from_bytes(b, 'big') << 1
    if n >> 128:
        n = (n ^ 0x87) & ((1 << 128) - 1)
    return n.to_bytes(16, 'big')


def _cmac(c, msg):
    L = c.encrypt_block(bytes(16))
    K1 = _dbl(L); K2 = _dbl(K1)
    if msg and len(msg) % 16 == 0:
        blocks = [msg[i:i + 16] for i in range(0, len(msg), 16)]
        blocks[-1] = _xor(blocks[-1], K1)
    else:
        pad = msg + b'\x80' + bytes(15 - len(msg) % 16)
        blocks = [pad[i:i + 16] for i in range(0, len(pad), 16)]
        blocks[-1] = _xor(blocks[-1], K2)
    x = bytes(16)
    for b in blocks:
        x = c.encrypt_block(_xor(x, b))
    return x


def _omac(c, t, msg):
    return _cmac(c, bytes(15) + bytes([t]) + msg)


def _ctr(c, n, data):
    ctr = int.from_bytes(n, 'big')
    out = bytearray()
    for i in range(0, len(data), 16):
        ks = c.encrypt_block(ctr.to_bytes(16, 'big'))
        ctr = (ctr + 1) & ((1 << 128) - 1)
        chunk = data[i:i + 16]
        out += bytes(a ^ b for a, b in zip(chunk, ks))
    return bytes(out)


def eax_encrypt(key, nonce, pt):
    c = Twofish128(key)
    N = _omac(c, 0, nonce); H = _omac(c, 1, b'')
    ct = _ctr(c, N, pt)
    tag = _xor(_xor(N, H), _omac(c, 2, ct))
    return ct + tag


def eax_decrypt(key, nonce, data):
    c = Twofish128(key)
    ct, tag = data[:-16], data[-16:]
    N = _omac(c, 0, nonce); H = _omac(c, 1, b'')
    if _xor(_xor(N, H), _omac(c, 2, ct)) != tag:
        raise ValueError('EAX tag mismatch')
    return _ctr(c, N, ct)


# ---------------------------------------------------------------- PT layer
KEY = bytes([137]) * 16
IV = bytes([16]) * 16


def decrypt_pkt(data):
    n = len(data)
    stage1 = bytes(data[n - 1 - i] ^ ((n - i * n) & 0xFF) for i in range(n))
    dec = eax_decrypt(KEY, IV, stage1)
    m = len(dec)
    stage3 = bytes(dec[i] ^ ((m - i) & 0xFF) for i in range(m))
    size = int.from_bytes(stage3[:4], 'big')
    xml = zlib.decompress(stage3[4:])
    assert len(xml) == size, (len(xml), size)
    return xml


def encrypt_pkt(xml):
    comp = len(xml).to_bytes(4, 'big') + zlib.compress(xml, 6)
    m = len(comp)
    stage3 = bytes(comp[i] ^ ((m - i) & 0xFF) for i in range(m))
    enc = eax_encrypt(KEY, IV, stage3)
    n = len(enc)
    out = bytearray(n)
    for i in range(n):
        out[n - 1 - i] = enc[i] ^ ((n - i * n) & 0xFF)
    return bytes(out)


if __name__ == '__main__':
    if sys.argv[1] == 'selftest':
        ct = Twofish128(bytes(16)).encrypt_block(bytes(16)).hex().upper()
        print(ct, ct == '9F589F5CF6122C32B6BFEC2F2AE8C35A')
    elif sys.argv[1] == 'd':
        open(sys.argv[3], 'wb').write(decrypt_pkt(open(sys.argv[2], 'rb').read()))
    elif sys.argv[1] == 'e':
        open(sys.argv[3], 'wb').write(encrypt_pkt(open(sys.argv[2], 'rb').read()))
