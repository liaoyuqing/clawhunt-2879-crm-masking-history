import pathlib
root = pathlib.Path(r"E:/AI接单/Clawhunt-4/delivery/work/2879/repo/docs/checks")
for name, n in [("pytest-ac2.log",32),("pytest-ac3.log",36),("pytest-ac4.log",34)]:
    lines = (root/name).read_text(encoding="utf-8").splitlines()
    tail = lines[-n:]
    print("=====", name, "total", len(lines), "tail", len(tail))
    for i, ln in enumerate(tail, 1):
        print(f"{i:2d}", ln[:110])
