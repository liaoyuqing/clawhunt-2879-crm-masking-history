import pathlib, sys
root = pathlib.Path(r"E:/AI接单/Clawhunt-4/delivery/work/2879/repo")
for p in sorted(root.glob("docs/checks/*.log")) + sorted(root.glob("docs/checks/*/*.log")):
    b = p.read_bytes()
    print(p.relative_to(root), len(b), "BOM" if b[:3] == b"\xef\xbb\xbf" else ("UTF16" if b[:2] in (b"\xff\xfe", b"\xfe\xff") else "no-bom"))
    try:
        b.decode("utf-8"); print("  utf8 ok")
    except Exception as e:
        print("  utf8 FAIL", e)
