"""numpy-only: 20 Hz 1-4 kHz onset envelopes of raw takes, for pairing takes
with bounces by cross-correlation. Resumable, stops after ~90 s.
  python take_env.py LIST.txt ROOT OUT_DIR"""
import os, sys, time, struct, hashlib
import numpy as np

def read_wav(p):
    with open(p, 'rb') as f:
        d = f.read()
    if d[:4] != b'RIFF' or d[8:12] != b'WAVE':
        raise ValueError('not wav')
    i, fmt, data = 12, None, None
    while i + 8 <= len(d):
        cid, sz = d[i:i+4], struct.unpack('<I', d[i+4:i+8])[0]
        if cid == b'fmt ':
            tag, ch, sr, _, _, bits = struct.unpack('<HHIIHH', d[i+8:i+24])
            if tag == 0xFFFE:
                tag = struct.unpack('<H', d[i+32:i+34])[0]
            fmt = (tag, ch, sr, bits)
        elif cid == b'data':
            data = d[i+8:i+8+sz]
        i += 8 + sz + (sz & 1)
    tag, ch, sr, bits = fmt
    if tag == 3:
        x = np.frombuffer(data, '<f4' if bits == 32 else '<f8').astype(np.float32)
    elif bits == 16:
        x = np.frombuffer(data, '<i2').astype(np.float32) / 32768
    elif bits == 24:
        b = np.frombuffer(data[: len(data) // 3 * 3], np.uint8).reshape(-1, 3)
        v = (b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16))
        v = np.where(v >= 1 << 23, v - (1 << 24), v)
        x = v.astype(np.float32) / (1 << 23)
    elif bits == 32:
        x = np.frombuffer(data, '<i4').astype(np.float32) / 2**31
    else:
        raise ValueError(f'bits {bits}')
    x = x[: len(x) // ch * ch].reshape(-1, ch).mean(axis=1)
    return x, sr

def envelope(x, sr, rate=20):
    hop = sr // rate
    win = 2048
    n = (len(x) - win) // hop
    if n < 10:
        return None
    f = np.fft.rfftfreq(win, 1 / sr)
    m = (f >= 1000) & (f < 4000)
    w = np.hanning(win).astype(np.float32)
    out = np.empty(n, np.float32)
    for s in range(0, n, 2000):
        idx = np.arange(s, min(n, s + 2000))
        fr = x[idx[:, None] * hop + np.arange(win)] * w
        out[idx] = np.log10((np.abs(np.fft.rfft(fr, axis=1))[:, m] ** 2).sum(1) + 1e-10)
    return out

if __name__ == '__main__':
    lst, root, out = sys.argv[1], sys.argv[2], sys.argv[3]
    os.makedirs(out, exist_ok=True)
    t0 = time.time(); done = 0
    for rel in open(lst, encoding='utf-8').read().splitlines():
        if not rel.strip():
            continue
        name = hashlib.sha1(rel.encode()).hexdigest()[:16] + '.npy'
        dest = os.path.join(out, name)
        if os.path.exists(dest):
            continue
        if time.time() - t0 > 90:
            break
        try:
            x, sr = read_wav(os.path.join(root, rel))
            e = envelope(x, sr)
            np.save(dest, e if e is not None else np.zeros(0, np.float32))
        except Exception as exc:
            np.save(dest, np.zeros(0, np.float32))
            print('ERR', rel, exc)
        done += 1
    left = sum(1 for r in open(lst, encoding='utf-8').read().splitlines() if r.strip() and not os.path.exists(os.path.join(out, hashlib.sha1(r.encode()).hexdigest()[:16] + '.npy')))
    print('done', done, 'left', left)
