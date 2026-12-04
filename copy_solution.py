import pathlib, hashlib, shutil
src = pathlib.Path(r"E:/AI接单/Clawhunt-4/delivery/work/2879/SOLUTION.md")
dst = pathlib.Path(r"E:/AI接单/Clawhunt-4/delivery/solutions/IronForge/2879-v1.md")
before = dst.read_text(encoding="utf-8") if dst.exists() else ""
print("old bytes", dst.stat().st_size if dst.exists() else None, "old chars", len(before))
shutil.copyfile(src, dst)
t = dst.read_text(encoding="utf-8")
print("new bytes", dst.stat().st_size, "new chars", len(t))
print("sha256", hashlib.sha256(dst.read_bytes()).hexdigest())
print("same_as_src", dst.read_bytes() == src.read_bytes())
