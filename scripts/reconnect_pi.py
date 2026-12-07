"""노트북에서 기존 Pi 릴리스에 재연결해 214번 E4B 평가를 회수한다."""
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.deploy import ssh_target

RELEASE = "r-32831fdb3c6c4ac9"
PORT = 8766
READY = b"SYSTEX_FORWARD_READY"
DEFAULT_PROFILE = ROOT / ".systex" / "pi-connection.json"
DEFAULT_OUTPUT = ROOT / "evidence" / "pi-models" / "all-checks-e4b.json"


def connection(profile):
    if not profile.is_file():
        raise ValueError("로컬 접속 설정이 필요합니다. docs/resume.md를 확인하세요.")
    config = json.loads(profile.read_text(encoding="utf-8-sig"))
    if not isinstance(config, dict) or set(config) != {"target", "identity"} or not all(
        isinstance(value, str) and value.strip() for value in config.values()
    ):
        raise ValueError("접속 설정에는 target과 identity 문자열이 필요합니다.")
    target = ssh_target(config["target"])
    identity = Path(config["identity"]).expanduser()
    if not identity.is_absolute() or not identity.is_file():
        raise ValueError("설정된 SSH 키 파일 경로를 확인하세요.")
    if not shutil.which("ssh"):
        raise ValueError("노트북에 OpenSSH 클라이언트가 필요합니다.")
    return target, identity


def run(profile, run_missing, wait, output):
    if not 0 <= wait <= 86400:
        raise ValueError("대기 시간은 0~86400초입니다.")
    target, identity = connection(profile)
    check = subprocess.run(
        [sys.executable, str(ROOT / "scripts/deploy.py"), target, "--identity", str(identity),
         "--port", str(PORT), "--ensure-running", RELEASE],
        check=True, stdout=subprocess.PIPE, encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING":"utf-8"}, timeout=100,
    )
    active = json.loads(check.stdout)
    if active.get("release") != RELEASE or active.get("health") != 200 or active.get("port") != PORT:
        raise ValueError("기존 릴리스와 포트를 확인할 수 없습니다.")
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    # The remote shell sends its marker only after SSH has set up the forwarding.
    # Closing stdin ends the remote cat and this invocation's tunnel.
    options = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
               "-o", "IdentitiesOnly=yes", "-o", "ExitOnForwardFailure=yes",
               "-o", "ConnectTimeout=10", "-o", "ServerAliveInterval=10", "-o", "ServerAliveCountMax=2",
               "-o", "ForwardAgent=no", "-i", str(identity), "-L", f"127.0.0.1:{port}:127.0.0.1:{PORT}",
               target, "echo SYSTEX_FORWARD_READY && cat >/dev/null"]
    tunnel = subprocess.Popen(options, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        if tunnel.stdout.readline().strip() != READY or tunnel.poll() is not None:
            raise ValueError("SSH 터널을 열지 못했습니다.")
        command = [sys.executable, str(ROOT / "scripts/resume_pi.py"), "--port", str(port),
                   "--wait", str(wait), "--out", str(output)]
        if run_missing:
            command.append("--run-missing")
        return subprocess.run(command, check=False).returncode
    finally:
        tunnel.stdin.close()
        tunnel.stdout.close()
        try:
            tunnel.wait(timeout=5)
        except subprocess.TimeoutExpired:
            tunnel.kill()
            tunnel.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, default=DEFAULT_PROFILE)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--run-missing", action="store_true", help="저장된 완료 결과가 없을 때 E4B 평가를 한 번 제출")
    parser.add_argument("--wait", type=int, default=0, metavar="SECONDS", help="진행 중인 평가를 조회할 최대 시간")
    parser.add_argument("--local-check", action="store_true", help="접속 없이 노트북 설정과 파일 경로만 확인")
    args = parser.parse_args()
    if args.local_check:
        connection(args.profile)
        print("로컬 SSH 설정과 키 경로를 확인했습니다.")
        return 0
    return run(args.profile, args.run_missing, args.wait, args.out)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"재개 오류: {exc}", file=sys.stderr)
        sys.exit(1)
