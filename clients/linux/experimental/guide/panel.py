#!/usr/bin/python3

import os
import secrets
import select
import subprocess
import tempfile
import threading
from pathlib import Path

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")

from gi.repository import Gtk, Gdk, GLib

ROOT = Path.home() / "Freefall-Linux"
SOURCE = Path(__file__).resolve().parents[4]

CLIENT = SOURCE / "clients/target/release/freefall-linux"
PYTHON = SOURCE / ".venv/bin/python"
BRAIN = SOURCE / "clients/scripts/fake_brain.py"

MODEL = "ollama:qwen3-vl:4b-instruct-q4_K_M"


class FreefallPanel:

    def __init__(self):

        self.cancel = threading.Event()
        self.running = False
        self.timer = None

        self.window = Gtk.Window(
            title="Freefall Linux"
        )

        self.window.set_default_size(580, 520)
        self.window.set_position(Gtk.WindowPosition.CENTER)
        self.window.connect("destroy", self.close)

        style = Gtk.CssProvider()

        style.load_from_data(b"""
        window {
            background-color: #10141c;
            color: #f4f5f7;
        }

        label {
            color: #f4f5f7;
        }

        entry {
            background-image: none;
            background-color: #202938;
            color: #ffffff;
            border: 1px solid #374151;
            border-radius: 9px;
            padding: 10px;
        }

        button {
            background-image: none;
            background-color: #2563eb;
            color: #ffffff;
            border: none;
            border-radius: 9px;
            padding: 12px;
        }

        button:hover {
            background-color: #3575ff;
        }

        button:disabled {
            background-color: #374151;
            color: #aab2bf;
        }

        #stop {
            background-color: #b91c1c;
        }

        #caption {
            background-color: #172033;
            color: #ffffff;
            font-size: 18px;
            padding: 18px;
        }
        """)

        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(),
            style,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

        box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=14,
        )

        box.set_border_width(24)

        self.window.add(box)

        heading = Gtk.Label(xalign=0)

        heading.set_markup(
            "<span size='xx-large'><b>Freefall</b></span>"
            "\n<span size='small'>LINUX • GUIDE PREVIEW</span>"
        )

        self.demo = Gtk.CheckButton(
            label="Demo mode — synthetic screen and scripted answers"
        )

        self.demo.set_active(True)

        self.target = Gtk.Entry()

        self.target.set_placeholder_text(
            "Application process ID for Private mode"
        )

        self.target.set_sensitive(False)

        self.demo.connect(
            "toggled",
            lambda widget: self.target.set_sensitive(
                not widget.get_active()
            ),
        )

        self.question = Gtk.Entry()

        self.question.set_text(
            "Explain what I should do next without taking control."
        )

        self.start_button = Gtk.Button(label="Start Guide")

        self.start_button.connect(
            "clicked",
            self.start,
        )

        self.stop_button = Gtk.Button(label="Stop")

        self.stop_button.set_name("stop")
        self.stop_button.set_sensitive(False)

        self.stop_button.connect(
            "clicked",
            self.stop,
        )

        preview = Gtk.Button(
            label="Preview Guide overlay"
        )

        preview.connect(
            "clicked",
            self.preview,
        )

        self.status = Gtk.Label(xalign=0)

        self.status.set_line_wrap(True)
        self.status.set_max_width_chars(60)

        self.status.set_text(
            "Ready. Demo mode does not capture your desktop."
        )

        for item in [
            heading,
            self.demo,
            self.target,
            self.question,
            self.start_button,
            self.stop_button,
            preview,
            self.status,
        ]:
            box.pack_start(item, False, False, 0)

        self.overlay = Gtk.Window(
            type=Gtk.WindowType.POPUP
        )

        self.overlay.set_keep_above(True)
        self.overlay.set_accept_focus(False)
        self.overlay.set_skip_taskbar_hint(True)

        self.caption = Gtk.Label()

        self.caption.set_name("caption")
        self.caption.set_line_wrap(True)
        self.caption.set_max_width_chars(55)

        self.overlay.add(self.caption)

        self.overlay.connect(
            "realize",
            lambda widget:
                widget.input_shape_combine_region(
                    cairo.Region()
                ),
        )

        self.window.show_all()

        if os.getenv("FREEFALL_PANEL_SMOKE") == "1":
            self.display("Guide overlay test", True)
            GLib.timeout_add(800, self.window.destroy)

    def preview(self, _):

        if not self.running:
            self.cancel.clear()

        self.display(
            "This is your Freefall Linux teaching overlay. "
            "You can click through it.",
            True,
        )

    def hide(self):

        self.overlay.hide()
        self.timer = None
        return False

    def display(self, message, overlay=False):

        self.status.set_text(str(message)[:600])

        if overlay and not self.cancel.is_set():

            self.caption.set_text(str(message)[:320])

            self.overlay.move(40, 50)
            self.overlay.show_all()

            if self.timer:
                GLib.source_remove(self.timer)

            self.timer = GLib.timeout_add_seconds(
                12,
                self.hide,
            )

        return False

    def report(self, message, overlay=False):

        GLib.idle_add(
            self.display,
            message,
            overlay,
        )

    def start(self, _):

        if self.running:
            return

        task = self.question.get_text().strip()

        target = self.target.get_text().strip()

        demo = self.demo.get_active()

        if not task:
            self.display("Enter a question.")
            return

        if not demo:

            if (
                not target.isascii()
                or not target.isdecimal()
                or len(target) > 10
                or not 1 < int(target) < 2**31
            ):
                self.display(
                    "Enter a valid application process ID."
                )
                return

        for required in [CLIENT, PYTHON, BRAIN]:

            if not required.exists():

                self.display(
                    f"Required component missing: {required}"
                )
                return

        self.cancel.clear()
        self.running = True

        self.start_button.set_sensitive(False)
        self.stop_button.set_sensitive(True)

        self.display("Starting Freefall Guide…")

        threading.Thread(
            target=self.worker,
            args=(task, target, demo),
            daemon=False,
        ).start()

    def worker(self, task, target, demo):

        brain = None
        client = None

        result = "Guide session finished."

        try:

            environment = dict(os.environ)

            environment["FREEFALL_OWNER_TOKEN"] = (
                secrets.token_hex(32)
            )

            environment.pop(
                "FREEFALL_OWNER_BRAIN",
                None,
            )

            with tempfile.TemporaryDirectory() as data:

                command = [
                    str(PYTHON),
                    str(BRAIN),
                    "--data-dir",
                    data,
                ]

                if not demo:

                    command.extend([
                        "--provider",
                        MODEL,
                    ])

                brain = subprocess.Popen(
                    command,
                    cwd=SOURCE,
                    env=environment,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    text=True,
                )

                for _ in range(300):

                    if self.cancel.is_set():
                        return

                    ready, _, _ = select.select(
                        [brain.stdout],
                        [],
                        [],
                        0.1,
                    )

                    if ready:
                        break

                else:

                    raise RuntimeError(
                        "Freefall brain startup timed out."
                    )

                line = brain.stdout.readline().strip()

                if not line.startswith("PORT "):

                    raise RuntimeError(
                        "Brain failed to start. Check terminal."
                    )

                port = int(line.split()[1])

                if not 1 <= port <= 65535:
                    raise RuntimeError("Invalid local port.")

                url = f"ws://127.0.0.1:{port}/v1/session"

                environment["FREEFALL_OWNER_BRAIN"] = url

                args = [
                    str(CLIENT),
                    "--brain",
                    url,
                    "--mode",
                    "guide",
                    "--text",
                    task,
                    "--seconds",
                    "300",
                ]

                if demo:

                    args.append("--fake")

                    self.report(
                        "Running demonstration…"
                    )

                else:

                    args.extend([
                        "--private",
                        "pid:" + target,
                        "--max-width",
                        "1280",
                    ])

                    self.report(
                        "Review the sharing request "
                        "in your terminal."
                    )

                if self.cancel.is_set():
                    return

                client = subprocess.Popen(
                    args,
                    cwd=SOURCE,
                    env=environment,
                    stdout=subprocess.PIPE,
                    text=True,
                )

                def monitor():

                    while client.poll() is None:

                        if self.cancel.wait(0.1):

                            if client.poll() is None:
                                client.terminate()

                            return

                threading.Thread(
                    target=monitor,
                    daemon=True,
                ).start()

                for line in client.stdout:

                    print(line, end="", flush=True)

                    if line.startswith("say: "):

                        self.report(
                            line[5:].strip(),
                            True,
                        )

                code = client.wait()

                if code and not self.cancel.is_set():

                    result = (
                        "Guide ended with an error. "
                        "Check your terminal."
                    )

        except Exception as error:

            result = str(error)

        finally:

            for process in [client, brain]:

                if process and process.poll() is None:

                    process.terminate()

                    try:

                        process.wait(timeout=5)

                    except subprocess.TimeoutExpired:

                        process.kill()
                        process.wait()

            if self.cancel.is_set():

                result = "Stopped."

            GLib.idle_add(
                self.finished,
                result,
            )

    def finished(self, result):

        self.running = False

        self.start_button.set_sensitive(True)
        self.stop_button.set_sensitive(False)

        self.status.set_text(result)

        return False

    def stop(self, *_):

        self.cancel.set()
        self.overlay.hide()

        self.status.set_text("Stopping…")

    def close(self, *_):

        self.cancel.set()
        self.overlay.hide()

        Gtk.main_quit()


if __name__ == "__main__":

    FreefallPanel()
    Gtk.main()
