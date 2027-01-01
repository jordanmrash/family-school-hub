"""Sign-in safety, tested only against a fake page on this Mac, never the real Skyward."""

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from runstate import SkywardGuard
from sources import skyward

LOGIN = """<label>Username<input type=text aria-label=Username></label><input type=password>
<button onclick="fetch('/attempt').then(() => document.getElementById('m').textContent = 'MSG')">Sign In</button><p id=m></p>"""


@pytest.fixture
def server():
    class Handler(BaseHTTPRequestHandler):
        attempts, message = 0, ""

        def do_GET(self):
            if self.path == "/attempt":
                Handler.attempts += 1
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(LOGIN.replace("MSG", Handler.message).encode())

        def log_message(self, *args):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield Handler, f"http://127.0.0.1:{httpd.server_port}/"
    httpd.shutdown()


CRED = {"username": "someone", "password": "not-a-real-password"}


def test_rejected_password_is_auth_failure_and_tried_once(server):
    handler, url = server
    handler.message = "Invalid login or password."
    with pytest.raises(skyward.AuthFailed):
        skyward.fetch(CRED, "ALEX", url=url, popup_timeout=2000)
    assert handler.attempts == 1


def test_other_sign_in_problem_is_not_an_auth_failure_and_hides_password(server):
    handler, url = server
    handler.message = "Skyward is down for maintenance."
    with pytest.raises(skyward.SkywardError) as error:
        skyward.fetch(CRED, "ALEX", url=url, popup_timeout=2000)
    assert not isinstance(error.value, skyward.AuthFailed)
    assert CRED["password"] not in str(error.value) and handler.attempts == 1


def test_guard_disables_after_two_consecutive_failures(tmp_path):
    path = tmp_path / "state" / "skyward.json"
    SkywardGuard(path).auth_failed()
    assert SkywardGuard(path).allowed()
    SkywardGuard(path).auth_failed()
    assert not SkywardGuard(path).allowed()
    SkywardGuard(path).reset()
    assert SkywardGuard(path).allowed()


def test_guard_success_clears_earlier_failure(tmp_path):
    guard = SkywardGuard(tmp_path / "s.json")
    guard.auth_failed()
    guard.succeeded()
    guard.auth_failed()
    assert guard.allowed()


def test_guard_blocks_when_its_file_is_damaged(tmp_path):
    path = tmp_path / "s.json"
    path.write_text("{oops")
    assert not SkywardGuard(path).allowed()
