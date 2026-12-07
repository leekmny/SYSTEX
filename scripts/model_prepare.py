"""온라인 준비 단계에서 명시한 GGUF만 영구 저장한다."""

import argparse
import json
import os
import shutil
import sys
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from systex.models import MODELS, model_dir, verify_file


def check_upstream(spec):
    url = f"https://huggingface.co/api/models/{spec['repository']}/revision/{spec['revision']}?blobs=true"
    with urllib.request.urlopen(url, timeout=30) as response:
        metadata = json.load(response)
    sibling = next((item for item in metadata["siblings"] if item["rfilename"] == spec["filename"]), {})
    if (metadata["sha"] != spec["revision"] or metadata.get("cardData", {}).get("license") != spec["card_license"]
            or sibling.get("size") != spec["size_bytes"] or sibling.get("lfs", {}).get("sha256") != spec["sha256"]):
        raise ValueError("원본 저장소의 리비전·라이선스·파일 정보와 manifest가 일치하지 않습니다.")


def prepare(names, folder, verify_only=False):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    missing = []
    for name in dict.fromkeys(names):
        spec = MODELS[name]
        final = folder / spec["filename"]
        if final.exists():
            verify_file(final, spec)
            print(f"{name} 기존 파일 SHA-256 확인", flush=True)
        else:
            missing.append(spec)
    if not missing:
        return
    if verify_only:
        raise ValueError("검증할 GGUF 파일이 없습니다.")
    needed = sum(spec["size_bytes"] for spec in missing) + 1024 ** 3
    free = shutil.disk_usage(folder).free
    print(f"모델 위치 {folder} · 필요 {needed:,} B (예비 1 GiB 포함) · 여유 {free:,} B", flush=True)
    if free < needed:
        raise ValueError(f"이 경로에 {needed-free:,} B의 공간이 더 필요합니다.")
    for spec in missing:
        check_upstream(spec)
        url = f"https://huggingface.co/{spec['repository']}/resolve/{spec['revision']}/{spec['filename']}"
        with tempfile.NamedTemporaryFile(prefix=".systex-model-", dir=folder, delete=False) as out:
            tmp = Path(out.name)
        try:
            with urllib.request.urlopen(url, timeout=60) as response, tmp.open("wb") as out:
                total = 0
                while block := response.read(4 * 1024 * 1024):
                    total += len(block)
                    if total > spec["size_bytes"]:
                        raise ValueError("원본 응답이 manifest 크기를 초과했습니다.")
                    out.write(block)
            verify_file(tmp, spec)
            final = folder / spec["filename"]
            try:
                os.link(tmp, final)
            except FileExistsError:
                verify_file(final, spec)
            print(f"{spec['filename']} SHA-256 확인", flush=True)
        finally:
            tmp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", choices=list(MODELS), nargs="+")
    parser.add_argument("--verify-only", action="store_true", help="네트워크 없이 파일을 검증합니다.")
    args = parser.parse_args()
    try:
        prepare(args.models, model_dir(), args.verify_only)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"준비 실패 · {exc}\n")


if __name__ == "__main__":
    main()
