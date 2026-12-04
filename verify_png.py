import subprocess, hashlib, pathlib
repo = r"E:/AI接单/Clawhunt-4/delivery/work/2879/repo"
names = ["ac1-masked-envelopes.png","ac2-digest-stability.png","ac3-startup-key.png","ac4-primary-handover.png","mutation-ac1.png","mutation-ac3.png","pg16-full-suite.png"]
for n in names:
    p = pathlib.Path(repo)/"docs/checks/screenshots"/n
    blob = subprocess.run(["git","show",f"HEAD:docs/checks/screenshots/{n}"], cwd=repo, capture_output=True).stdout
    print(n, "disk", len(p.read_bytes()), hashlib.sha256(p.read_bytes()).hexdigest()[:10], "head", len(blob), hashlib.sha256(blob).hexdigest()[:10], "SAME" if blob == p.read_bytes() else "DIFF")
