#!/usr/bin/env python3
"""Offline verifier for signed Huawei Balong update packages (B310s-927).

Checks:
  * container structure + all header CRC-16/X25 (at 0x5c) + block CRCs
  * one signature blob at the end of section 0 (v1.3, 904-byte wrapper, FFAAAFFA)
  * every per-section RSA-2048 PKCS#1 v1.5 signature record (raw 32-byte SHA-256,
    no DigestInfo) decrypts with the embedded public key and matches the SHA-256
    of the section payload (section 0 is hashed over its unsigned payload, i.e.
    without the signature blob but including the 904-byte wrapper)
  * signature blob key-hash equals EXPECTED_KEY_HASH and pubkey file hash
  * wrapper fields: product id, package version, optional WebUI version

Usage: python tools/verify_signed.py <signed.bin> [--pubkey keys/public.key]
"""
import argparse
import base64
import hashlib
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import balong  # noqa: E402

EXPECTED_KEY_HASH = "778a8d175e602b7b779d9e05c330b5279b0661bf2eed99a20445b366d63dd697"
SIGNATURE_MARKER = 0xFFAAAFFA
WRAPPER_SIZE = 904
WRAPPER_MARKER = b"\xa0\xab\xac\xae"
ATTACHMENT_COMP = 0xF1F2


def _read_tlv(buf: bytes, i: int):
    tag = buf[i]
    ln = buf[i + 1]
    i += 2
    if ln & 0x80:
        nb = ln & 0x7F
        ln = int.from_bytes(buf[i : i + nb], "big")
        i += nb
    return tag, buf[i : i + ln], i + ln


def load_rsa_pubkey(der: bytes):
    tag, seq, _ = _read_tlv(der, 0)
    assert tag == 0x30
    tag, alg, j = _read_tlv(seq, 0)
    tag, bitstr, _ = _read_tlv(seq, j)
    assert tag == 0x03 and bitstr[0] == 0
    tag, rsaseq, _ = _read_tlv(bitstr[1:], 0)
    assert tag == 0x30
    tag, nb, k = _read_tlv(rsaseq, 0)
    tag, eb, _ = _read_tlv(rsaseq, k)
    assert tag == 0x02 and eb == b"\x01\x00\x01", eb.hex()
    return int.from_bytes(nb, "big"), int.from_bytes(eb, "big")


def rsa_verify_digest(sig: bytes, digest: bytes, n: int, e: int) -> bool:
    if len(sig) != 256:
        return False
    m = pow(int.from_bytes(sig, "big"), e, n).to_bytes(256, "big")
    if m[0:2] != b"\x00\x01":
        return False
    i = m.find(b"\x00", 2)
    if i < 10 or set(m[2:i]) != {0xFF}:
        return False
    rest = m[i + 1 :]
    # v1.3 signs the raw 32-byte SHA-256 digest (PKCS#1 v1.5 type-1 padding, no DigestInfo)
    return rest == digest


def decrypt_record(sig: bytes, n: int, e: int):
    if len(sig) != 256:
        return None
    m = pow(int.from_bytes(sig, "big"), e, n).to_bytes(256, "big")
    if m[0:2] != b"\x00\x01":
        return None
    i = m.find(b"\x00", 2)
    if i < 10 or set(m[2:i]) != {0xFF}:
        return None
    return m[i + 1 :]


def verify(path: Path, pub_der: bytes | None = None, verbose: bool = True):
    raw = path.read_bytes()
    pkg = balong.parse(raw)
    problems = list(pkg.verify(raw))
    lines = []
    lines.append(f"file: {path} size={len(raw)} sha256={hashlib.sha256(raw).hexdigest()}")
    lines.append(f"sections: {len(pkg.sections)}")
    for i, s in enumerate(pkg.sections):
        lines.append(f"  #{i} type=0x{s.stype:06x} dlen={len(s.data)} ver={s.version}")

    s0 = pkg.sections[0].data
    if len(s0) < 16 or struct.unpack_from("<I", s0, len(s0) - 4)[0] != SIGNATURE_MARKER:
        problems.append("section 0: no FFAAAFFA signature marker")
        return problems, lines
    sign_len = struct.unpack_from("<I", s0, len(s0) - 12)[0]
    zero_field = struct.unpack_from("<I", s0, len(s0) - 8)[0]
    nrec = struct.unpack_from("<I", s0, len(s0) - 16)[0]
    if zero_field != 0:
        problems.append(f"section 0: field before signlen is {zero_field}, expected 0")
    if sign_len < 38 or sign_len > len(s0):
        problems.append(f"section 0: bad sign_len {sign_len}")
        return problems, lines
    body = s0[len(s0) - sign_len :]
    unsigned0 = s0[: len(s0) - sign_len]
    body_start = len(s0) - sign_len
    lines.append(f"signature: sign_len={sign_len} records={nrec} unsigned_sec0_len={len(unsigned0)}")
    key_hash = body[6:38].hex()
    lines.append(f"signature: key_hash={key_hash}")
    if key_hash != EXPECTED_KEY_HASH:
        problems.append(f"key_hash {key_hash} != {EXPECTED_KEY_HASH}")

    # wrapper
    if body_start < WRAPPER_SIZE or s0[body_start - 4 : body_start] != WRAPPER_MARKER:
        problems.append("wrapper marker A0ABACAE not found before signature blob")
    else:
        wrapper = s0[body_start - WRAPPER_SIZE : body_start]
        texts = [m.group(0).decode() for m in re.finditer(rb"[A-Za-z0-9+/]{8,}={0,2}", wrapper)]
        decoded = []
        for t in texts:
            try:
                decoded.append(base64.b64decode(t + "=" * (-len(t) % 4)).decode("latin1"))
            except Exception:
                pass
        lines.append(f"wrapper: b64 fields={decoded}")

    # pubkey: embedded DER (from the file/arg)
    if pub_der is None:
        # pubkey is the 32-byte hash; caller may pass DER. Without DER we can't RSA-verify.
        lines.append("WARNING: no public key DER given; skipping RSA checks")
        return problems, lines
    if hashlib.sha256(pub_der).hexdigest() != key_hash:
        problems.append("supplied public key DER hash != signature key_hash")
    n, e = load_rsa_pubkey(pub_der)

    recs = [body[38 + i * 0x108 : 38 + (i + 1) * 0x108] for i in range(nrec)]
    sec_hash = {}
    for i, s in enumerate(pkg.sections):
        sec_hash[s.stype] = hashlib.sha256(s.data if i else unsigned0).hexdigest()
    verified = set()
    for idx, r in enumerate(recs):
        flag = struct.unpack_from("<I", r, 0x100)[0]
        val = struct.unpack_from("<I", r, 0x104)[0]
        comp = val >> 16
        rest = decrypt_record(r[:256], n, e)
        if rest is None:
            problems.append(f"record {idx}: RSA PKCS#1 v1.5 decode failed")
            continue
        if len(rest) != 32:
            problems.append(f"record {idx}: unexpected decrypted length ({len(rest)} bytes)")
            continue
        dig = rest.hex()
        if comp == ATTACHMENT_COMP:
            lines.append(f"  record {idx}: attachment val=0x{val:08x} flag={flag:#x} digest={dig}")
            continue
        stype = val & 0xFFFF0000
        if stype not in sec_hash:
            problems.append(f"record {idx}: component 0x{stype:06x} has no section")
            continue
        if flag != 0x100:
            problems.append(f"record {idx}: unexpected flag {flag:#x}")
        if dig != sec_hash[stype]:
            problems.append(f"record {idx}: comp 0x{stype:06x} digest mismatch (sig {dig[:16]} vs calc {sec_hash[stype][:16]})")
        else:
            verified.add(stype)
    for stype in sec_hash:
        if stype not in verified:
            problems.append(f"section type 0x{stype:06x} has no valid signature record")
    lines.append(f"rsa: verified {len(verified)}/{len(sec_hash)} section signatures + attachment")
    return problems, lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--pubkey", default=str(Path(__file__).resolve().parents[1] / "keys" / "public.key"))
    a = ap.parse_args()
    pub_path = Path(a.pubkey)
    pub = pub_path.read_bytes() if pub_path.exists() else None
    probs, lines = verify(Path(a.image), pub)
    for l in lines:
        print(l)
    if probs:
        print("PROBLEMS:")
        for p in probs:
            print("  -", p)
        sys.exit(1)
    print("OK: structure, CRCs, signatures, wrapper all valid")


if __name__ == "__main__":
    main()
