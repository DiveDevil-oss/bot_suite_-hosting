"""These tests start real (tiny) bot processes, so they take a few seconds each."""
import json
import time

from conftest import SDK_LOOP_BOT
from manager.process_manager import ProcessManager


def test_start_and_graceful_stop_without_blocking(project):
    project.add_bot("b", SDK_LOOP_BOT)
    ok, msg = project.pm.start("b")
    assert ok, msg
    status = project.bot_dir("b") / "status.json"
    assert project.wait_for(lambda: status.exists() and json.loads(status.read_text())["bot"] == "running")

    t = time.time()
    project.pm.stop("b")
    assert time.time() - t < 0.2, "stop() must not block the UI"
    assert project.state("b") == "stopping"
    assert project.wait_for(lambda: project.state("b") == "stopped")
    assert project.pm.status("b")["last_exit_code"] == 0
    assert json.loads(status.read_text())["bot"] == "stopped"
    assert "killed" not in project.kinds("b")


def test_crash_restarts_then_gives_up(project):
    project.add_bot("c", "import sys; print('boom'); sys.exit(3)",
                    restart_policy="on-failure", restart_limit=2, restart_backoff_sec=0.1)
    project.pm.start("c")
    assert project.wait_for(lambda: "gave_up" in project.kinds("c"))
    assert project.kinds("c").count("crashed") == 2
    assert project.kinds("c").count("restarting") == 2
    assert project.state("c") == "crashed"
    assert project.pm.status("c")["restarts"] == 2


def test_clean_exit_is_not_restarted_on_failure_policy(project):
    project.add_bot("d", "print('done')", restart_policy="on-failure", restart_backoff_sec=0.1)
    project.pm.start("d")
    assert project.wait_for(lambda: "exited" in project.kinds("d"))
    time.sleep(0.4)
    project.events += project.pm.tick()
    assert "restarting" not in project.kinds("d")


def test_env_file_and_sdk_path_reach_the_bot(project):
    project.add_bot("e", """
        import os, bot_suite_sdk
        print("SECRET=" + os.environ["MY_SECRET"])
        print("NAME=" + os.environ["BOT_SUITE_NAME"])
    """)
    (project.bot_dir("e") / ".env").write_text('MY_SECRET="s3cr3t value"\n', encoding="utf-8")
    project.pm.start("e")
    assert project.wait_for(lambda: project.state("e") == "stopped")
    log = (project.bot_dir("e") / "bot.log").read_text()
    assert "SECRET=s3cr3t value" in log and "NAME=e" in log


def test_restart_stops_then_starts(project):
    project.add_bot("r", SDK_LOOP_BOT)
    project.pm.start("r")
    first_pid = project.pm.status("r")["pid"]
    project.pm.restart("r")
    assert project.wait_for(lambda: project.state("r") == "running" and project.pm.status("r")["pid"] != first_pid)


def test_log_rotation_keeps_writing_to_bot_log(project):
    project.add_bot("l", """
        import time
        for i in range(4000):
            print(f"line {i:05d} " + "x" * 60)
            if i % 200 == 0:
                time.sleep(0.05)
        time.sleep(30)
    """, log_max_mb=0.05, log_backups=2)
    import manager.process_manager as pmmod
    pmmod.ROTATE_CHECK_EVERY_S = 0.2
    try:
        project.pm.start("l")
        log = project.bot_dir("l") / "bot.log"
        assert project.wait_for(lambda: (project.bot_dir("l") / "bot.log.2").exists(), timeout=20)
        time.sleep(0.5)
        data = log.read_bytes()
        assert b"\x00" not in data, "after truncation the bot must append at the new end of the file"
        assert len(data) < 0.05 * 1024 * 1024 * 3
        assert not (project.bot_dir("l") / "bot.log.3").exists()
    finally:
        pmmod.ROTATE_CHECK_EVERY_S = 5.0


def test_watchdog_restarts_a_silent_bot(project):
    project.add_bot("w", "import time; time.sleep(60)", watchdog_sec=1, restart_limit=1)
    project.pm.start("w")
    assert project.wait_for(lambda: "stuck" in project.kinds("w"))
    assert project.wait_for(lambda: project.state("w") == "running")
    assert project.wait_for(lambda: "gave_up" in project.kinds("w"))


def test_new_panel_reattaches_and_can_stop_gracefully(project):
    project.add_bot("a", SDK_LOOP_BOT)
    project.pm.start("a")
    pid = project.pm.status("a")["pid"]
    assert (project.path / ".runtime.json").exists()

    # Simulate closing the panel ("leave running") and opening a new one.
    pm2 = ProcessManager(project.path, sdk_dir=project.pm.sdk_dir)
    pm2.load_specs(project.registry)
    assert pm2.adopt_running() == ["a"]
    assert pm2.status("a")["pid"] == pid and pm2.status("a")["adopted"]

    pm2.stop("a")
    end = time.time() + 10
    while time.time() < end and pm2.status("a")["state"] != "stopped":
        pm2.tick()
        time.sleep(0.1)
    assert pm2.status("a")["state"] == "stopped"
    assert "stop requested by control panel" in (project.bot_dir("a") / "bot.log").read_text()
    assert not (project.path / ".runtime.json").exists()
    project.pm.runtime["a"].proc = None  # the first manager no longer owns it


def test_recycled_pid_is_not_adopted(project):
    project.add_bot("p", SDK_LOOP_BOT)
    project.pm.start("p")
    info = json.loads((project.path / ".runtime.json").read_text())
    info["p"]["create_time"] -= 1000  # same PID, different process start time
    (project.path / ".runtime.json").write_text(json.dumps(info))
    pm2 = ProcessManager(project.path)
    pm2.load_specs(project.registry)
    assert pm2.adopt_running() == []
