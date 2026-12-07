import json
from unittest.mock import MagicMock, patch

import pytest

from scripts import reconnect_pi as reconnect


@pytest.fixture(autouse=True)
def local_ssh_client(monkeypatch):
    # The unit tests intercept both subprocesses. The offline test image needs no SSH client.
    monkeypatch.setattr(reconnect.shutil, "which", lambda _: "ssh")


def test_resume_stops_if_release_does_not_match(tmp_path):
    profile = tmp_path / "pi.json"
    key = tmp_path / "identity"
    key.touch()
    profile.write_text(json.dumps({"target": "test-user@example.invalid", "identity": str(key)}))
    with patch.object(reconnect.subprocess, "run") as call, patch.object(reconnect.subprocess, "Popen") as tunnel:
        call.return_value.stdout = '{"release":"other","health":200,"port":8766}'
        with pytest.raises(ValueError):
            reconnect.run(profile, True, 5, tmp_path / "e4b.json")
        tunnel.assert_not_called()


def test_tunnel_closes_after_recovery_and_preserves_status(tmp_path):
    key = tmp_path / "identity"
    key.touch()
    profile = tmp_path / "pi.json"
    profile.write_text(json.dumps({"target": "pi-test", "identity": str(key)}))
    child = MagicMock()
    child.stdout.readline.return_value = reconnect.READY + b"\n"
    child.poll.return_value = None
    with patch.object(reconnect.subprocess, "run") as call, patch.object(reconnect.subprocess, "Popen", return_value=child):
        call.side_effect = [MagicMock(stdout=json.dumps({"release": reconnect.RELEASE, "port":8766, "health":200})), MagicMock(returncode=2)]
        assert reconnect.run(profile, False, 5, tmp_path / "e4b.json") == 2
        assert "--run-missing" not in call.call_args.args[0]
        child.stdin.close.assert_called_once()
        child.wait.assert_called()
