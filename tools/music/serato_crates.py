"""
Write Serato subcrates from crates.json ({"MixBuddy%%Rap": [path relative to Music], ...}).
Run on the PC from the Music folder: python serato_crates.py crates.json
Copies the header (columns) from an existing crate; only touches MixBuddy* crates.
"""
import json, os, struct, sys

SUB = os.path.join("_Serato_", "Subcrates")


def tag(t, b):
    return t + struct.pack(">I", len(b)) + b


def main(crates_json, music_prefix="Users/brahi/Music/"):
    any_crate = next(f for f in os.listdir(SUB) if f.endswith(".crate") and not f.startswith("MixBuddy"))
    src = open(os.path.join(SUB, any_crate), "rb").read()
    head = src[:src.index(b"otrk")] if b"otrk" in src else src
    for name, paths in json.load(open(crates_json, encoding="utf-8")).items():
        out = bytearray(head)
        for p in paths:
            out += tag(b"otrk", tag(b"ptrk", (music_prefix + p).encode("utf-16-be")))
        with open(os.path.join(SUB, name + ".crate"), "wb") as fh:
            fh.write(bytes(out))


if __name__ == "__main__":
    main(*sys.argv[1:])
