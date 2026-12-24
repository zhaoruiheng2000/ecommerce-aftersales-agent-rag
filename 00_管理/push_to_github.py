# -*- coding: utf-8 -*-
"""通过 gh api (Git Data API) 将本项目完整推送到 GitHub 公共仓库。

原因：当前环境 git 直连 github.com:443 被代理 502 阻断，但 api.github.com 可达。
用法：python -X utf8 00_管理/push_to_github.py
"""
import base64
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OWNER = "zhaoruiheng2000"
REPO = "ecommerce-aftersales-agent-rag"
API = f"repos/{OWNER}/{REPO}"
TMP = ROOT / "00_管理" / "_push_payload.json"
MSG = "feat: initial release of after-sales Agent with RAG, handoff rules and evaluation"


def gh(method: str, endpoint: str, payload: dict | None = None) -> dict:
    cmd = ["gh", "api", "-X", method, endpoint]
    if payload is not None:
        TMP.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        cmd += ["--input", str(TMP)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise RuntimeError(f"{method} {endpoint} failed: {r.stderr.strip() or r.stdout.strip()}")
    return json.loads(r.stdout)


def ensure_nonempty():
    """空仓库无法调用 Git Data API，先用 Contents API 创建根 README.md。"""
    r = subprocess.run(["gh", "api", f"{API}/git/ref/heads/main"], capture_output=True, text=True, encoding="utf-8")
    if r.returncode == 0:
        return json.loads(r.stdout)["object"]["sha"]
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    gh("PUT", f"{API}/contents/README.md", {
        "message": "chore: initialize repository with README",
        "content": base64.b64encode(readme.encode("utf-8")).decode("ascii"),
    })
    r = subprocess.run(["gh", "api", f"{API}/git/ref/heads/main"], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise RuntimeError("无法获取 main 引用: " + r.stderr.strip())
    return json.loads(r.stdout)["object"]["sha"]


def main():
    head_sha = ensure_nonempty()
    print("HEAD:", head_sha)
    files = sorted(p for p in ROOT.rglob("*")
                   if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts
                   and p.name != "_push_payload.json")
    entries = []
    for p in files:
        rel = p.relative_to(ROOT).as_posix()
        if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif"):
            blob = gh("POST", f"{API}/git/blobs", {
                "content": base64.b64encode(p.read_bytes()).decode("ascii"),
                "encoding": "base64",
            })
            entries.append({"path": rel, "mode": "100644", "type": "blob", "sha": blob["sha"]})
            print("BLOB:", rel)
        else:
            text = p.read_text(encoding="utf-8-sig")
            entries.append({"path": rel, "mode": "100644", "type": "blob", "content": text})
    print("FILES:", len(entries))
    tree = gh("POST", f"{API}/git/trees", {"tree": entries})
    print("TREE:", tree["sha"])
    commit = gh("POST", f"{API}/git/commits", {"message": MSG, "tree": tree["sha"], "parents": [head_sha]})
    print("COMMIT:", commit["sha"])
    ref = gh("PATCH", f"{API}/git/refs/heads/main", {"sha": commit["sha"], "force": False})
    print("REF:", ref["ref"], ref["object"]["sha"])
    TMP.unlink(missing_ok=True)
    print("DONE: https://github.com/" + OWNER + "/" + REPO)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("ERROR:", e, file=sys.stderr)
        raise
