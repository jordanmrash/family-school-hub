"""Which AI, if any, suits a computer. The computers here are invented."""

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import hardware
from hardware import Computer
from llm import runner
from tests.test_own_ai import own  # noqa: F401
from tests.test_server import site  # noqa: F401
from tests.test_summaries import mail


def mac(memory, **more):
    return Computer(
        **(
            {
                "system": "mac",
                "chip": "Apple M3",
                "memory": memory,
                "apple": True,
                "graphics": "",
                "video": 0,
                "disk": 200,
                "version": 15,
            }
            | more
        )
    )


def pc(memory, video, graphics="NVIDIA GeForce RTX 4060", **more):
    return Computer(
        **(
            {
                "system": "windows",
                "chip": "Intel",
                "memory": memory,
                "apple": False,
                "graphics": graphics,
                "video": video,
                "disk": 200,
                "version": 22631,
            }
            | more
        )
    )


@pytest.mark.parametrize(
    "computer,model",
    [
        (mac(8), None),
        (mac(16), "gemma4:e4b-it-qat"),
        (mac(18), "gemma4:e4b-it-qat"),
        (mac(24), "gemma4:12b-it-qat"),
        (mac(36), "gemma4:12b-it-qat"),
        (mac(48), "gemma4:26b-a4b-it-qat"),
        (pc(16, 8), "gemma4:e4b-it-qat"),
        (pc(32, 12), "gemma4:12b-it-qat"),
        (pc(64, 24), "gemma4:26b-a4b-it-qat"),
        (pc(16, 8, "AMD Radeon RX 7600"), "gemma4:e4b-it-qat"),
        (pc(32, 4), None),
        (pc(64, 0, ""), None),
        (pc(8, 8), None),
        (mac(64, apple=False, chip="Intel Core i9"), None),
    ],
)
def test_each_computer_gets_one_suggestion_or_none(computer, model):
    got = hardware.suggest(computer)
    assert (got["model"], got["fits"]) == (model, model is not None) and got["reason"]


def test_a_full_disk_or_old_system_is_explained():
    assert "GB" in hardware.suggest(mac(16, disk=10))["reason"] and not hardware.suggest(mac(16, disk=10))["fits"]
    assert "macOS 14" in hardware.suggest(mac(16, version=13))["reason"]
    assert "Windows" in hardware.suggest(pc(16, 8, version=18363))["reason"]


def test_a_smaller_model_is_not_blocked_by_a_bigger_ones_disk_space():
    assert hardware.suggest(mac(64, disk=22))["model"] == "gemma4:12b-it-qat"
    assert hardware.suggest(mac(16, disk=3), ["gemma4:e4b-it-qat"])["ready"]  # already downloaded


def test_this_computer_can_be_read():
    found = hardware.inspect()
    assert (
        found.system == ("windows" if sys.platform == "win32" else "mac")
        and found.memory >= 2
        and found.disk >= 0
        and found.version > 0
    )


def test_a_part_that_cannot_be_read_does_not_stop_the_check(monkeypatch):
    monkeypatch.setattr(hardware, "_memory", lambda: 1 / 0)
    monkeypatch.setattr(hardware, "_graphics", lambda: 1 / 0)
    got = hardware.suggest(hardware.inspect())
    assert not got["fits"] and "couldn’t" in got["reason"]


@pytest.fixture
def programs(monkeypatch, tmp_path):
    """Pretend AI programs: programs(Ollama={path: (code, body)}) starts one and points the check at it."""
    started = []

    def start(folders=(), **pages):
        table = []
        for name, _, folder, sign in hardware.PROGRAMS:
            url = "http://127.0.0.1:9"
            if name.replace(" ", "").replace(".", "") in pages:
                answers = pages.pop(name.replace(" ", "").replace(".", ""))

                class Page(BaseHTTPRequestHandler):
                    replies = answers

                    def do_GET(self):
                        code, body = self.replies.get(self.path, (404, {}))
                        self.send_response(code)
                        self.end_headers()
                        self.wfile.write(json.dumps(body).encode())

                    def log_message(self, *a):
                        pass

                httpd = HTTPServer(("127.0.0.1", 0), Page)
                threading.Thread(target=httpd.serve_forever, args=(0.02,), daemon=True).start()
                started.append(httpd)
                url = f"http://127.0.0.1:{httpd.server_port}"
            table.append((name, url, folder, sign))
        monkeypatch.setattr(hardware, "PROGRAMS", tuple(table))
        monkeypatch.setattr(hardware, "_installed", lambda name, folder: name in folders)
        return {p["name"]: p for p in hardware.programs()}

    yield start
    for httpd in started:
        httpd.shutdown()
        httpd.server_close()


def models(*names):
    return {"/v1/models": (200, {"data": [{"id": n} for n in names]})}


HEALTHY = {"/health": (200, {"status": "healthy", "engine_pool": {}})}


def test_running_programs_and_their_usable_models_are_found(programs):
    found = programs(
        Ollama=models("small", "big:cloud", "big:120b-cloud"), LMStudio=models("gemma", "text-embedding-nomic")
    )
    assert found["Ollama"]["models"] == ["small"] and found["LM Studio"]["models"] == [
        "gemma"
    ]  # nothing that runs in the cloud, or can't write
    assert found["LM Studio"]["running"] and not found["LM Studio"]["locked"] and "oMLX" not in found


def test_a_program_that_wants_a_key_is_found(programs):
    found = programs(oMLX=HEALTHY | {"/v1/models": (401, {})})
    assert found["oMLX"]["running"] and found["oMLX"]["locked"] and found["oMLX"]["models"] == []


def test_other_programs_are_recognized(programs):
    found = programs(
        Jan={
            "/v1/models": (
                200,
                {"data": [{"id": "home", "owned_by": "llama.cpp"}, {"id": "gpt-x", "owned_by": "remote"}]},
            )
        },
        Lemonade={
            "/v1/models": (
                200,
                {"data": [{"id": "home", "recipe": "llamacpp"}, {"id": "fireworks.kimi", "recipe": "cloud"}]},
            )
        },
        llamacpp={"/v1/models": (200, {"data": [{"id": "home", "owned_by": "llamacpp"}]})},
        Unsloth={"/api/health": (200, {"service": "Unsloth UI Backend"}), "/v1/models": (401, {})},
    )
    assert {n: p["models"] for n, p in found.items()} == {
        "Jan": ["home"],
        "Lemonade": ["home"],
        "llama.cpp": ["home"],
        "Unsloth": [],
    }
    assert found["Unsloth"]["locked"]


def test_unrelated_programs_on_shared_ports_are_ignored(programs):
    assert (
        programs(llamacpp=models("x"), Unsloth={"/v1/models": (403, {})}) == {}
    )  # 8080 and 8888 are popular, 8888 with Jupyter


def test_another_program_on_the_same_port_is_not_mistaken_for_omlx(programs):
    assert programs(oMLX=models("x")) == {}


def test_a_program_that_is_installed_but_off_is_found(programs):
    found = programs(folders=["LM Studio"])
    assert list(found) == ["LM Studio"] and not found["LM Studio"]["running"]


def test_odd_answers_do_not_stop_the_check(programs):
    assert programs(Ollama={"/v1/models": (200, ["?"])}, LMStudio={"/v1/models": (500, {})}) == {}
    assert programs(Ollama={"/v1/models": (200, {"data": None})})["Ollama"]["models"] == []


def test_addresses_shown_are_ones_the_app_accepts():
    for _, url, _, _ in hardware.PROGRAMS:
        assert runner.own_address(url).startswith("http://localhost:")


def test_setup_can_ask_but_other_websites_cannot(site, monkeypatch, programs):  # noqa: F811
    programs(Ollama=models("gemma4:e4b-it-qat"), folders=["LM Studio"])
    monkeypatch.setattr(hardware, "inspect", lambda: mac(16))
    code, text = site.call("/api/hardware")
    got = json.loads(text)
    assert code == 200 and got["model"] == "gemma4:e4b-it-qat" and got["ready"] and "16 GB" in got["computer"]
    assert [p["name"] for p in got["programs"]] == ["Ollama", "LM Studio"]
    assert site.call("/api/hardware", Origin="https://evil.example")[0] == 403


def test_long_emails_fit_a_home_ais_small_memory_and_thinking_is_off(own):  # noqa: F811
    runner.summarize(mail(), "x" * 50_000, own.ai)
    assert len(json.dumps(own.seen[0]["messages"])) < 9_000 and own.seen[0]["reasoning_effort"] == "none"
