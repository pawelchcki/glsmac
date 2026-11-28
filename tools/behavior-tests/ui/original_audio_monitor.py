"""Capture original game audio from an isolated virtual output monitor."""

from array import array
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError


SINK = "smac_original_probe"
FORMAT = "s16le"
RATE = 44100
CHANNELS = 2
PULSE_FORMAT = (f"--format={FORMAT}", f"--rate={RATE}", f"--channels={CHANNELS}")


def wait_for_socket(socket, process):
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise ProtocolError("isolated audio service exited before creating its socket")
        if socket.is_socket():
            return
        time.sleep(.05)
    raise ProtocolError("isolated audio service did not create its socket")


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=6)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def list_devices(kind, environment):
    encoded = subprocess.check_output(["pactl", "-f", "json", "list", kind], env=environment, timeout=6)
    return json.loads(encoded)


def pcm_stats(path):
    pcm = array("h")
    pcm.frombytes(path.read_bytes())
    if sys.byteorder != "little":
        pcm.byteswap()
    if len(pcm) < RATE * CHANNELS or len(pcm) % CHANNELS:
        raise ProtocolError("virtual audio monitor did not capture at least a second of complete sample frames")
    peak = max(abs(sample) for sample in pcm)
    signal = sum(abs(sample) >= 32 for sample in pcm)
    return {"peak": peak, "signal_samples": signal, "total_samples": len(pcm)}


def record(path, environment, seconds=2.2, stimulus=None):
    log = path.with_suffix(".log")
    with path.open("wb") as data, log.open("wb") as errors:
        player = subprocess.Popen(["pacat", "--record", "-d", f"{SINK}.monitor", *PULSE_FORMAT, "--latency-msec=80"],
                                  env=environment, stdout=data, stderr=errors)
        try:
            if stimulus is None:
                time.sleep(seconds)
            else:
                time.sleep(.25)
                subprocess.run(["pacat", "--playback", "-d", SINK, *PULSE_FORMAT], input=stimulus,
                               env=environment, stdout=errors, stderr=errors, timeout=5, check=True)
                time.sleep(.45)
            if player.poll() is not None:
                raise ProtocolError("virtual audio monitor exited during capture")
        finally:
            stop(player)
    return pcm_stats(path)


def test_tone():
    samples = array("h", (int(3200 * math.sin(2 * math.pi * 440 * frame / RATE))
                         for frame in range(RATE) for _ in range(CHANNELS)))
    if sys.byteorder != "little":
        samples.byteswap()
    return samples.tobytes()


@contextmanager
def private_sink(artifacts):
    with tempfile.TemporaryDirectory(prefix="smac-sink-") as temporary:
        runtime = Path(temporary)
        config = runtime / "config/wireplumber/wireplumber.conf.d"
        config.mkdir(parents=True)
        (config / "20-private-monitor.conf").write_text(
            "wireplumber.profiles = { main = { hardware.audio = disabled "
            "hardware.bluetooth = disabled hardware.video-capture = disabled } }\n"
        )
        pulse = runtime / "pulse/native"
        environment = dict(os.environ, XDG_RUNTIME_DIR=str(runtime), XDG_CONFIG_HOME=str(runtime / "config"),
                           XDG_STATE_HOME=str(runtime / "state"), PIPEWIRE_RUNTIME_DIR=str(runtime),
                           PULSE_SERVER=f"unix:{pulse}")
        services = []
        with (artifacts / "virtual-services.log").open("wb") as log:
            def start(name):
                process = subprocess.Popen([name], env=environment, stdout=log, stderr=log)
                services.append(process)
                return process

            try:
                wait_for_socket(runtime / "pipewire-0", start("pipewire"))
                wait_for_socket(pulse, start("pipewire-pulse"))
                start("wireplumber")
                subprocess.run(["pactl", "load-module", "module-null-sink", f"sink_name={SINK}",
                                f"rate={RATE}", f"channels={CHANNELS}"], env=environment, stdout=log,
                               stderr=log, timeout=6, check=True)
                sinks = [sink["name"] for sink in list_devices("sinks", environment)]
                sources = [source["name"] for source in list_devices("sources", environment)]
                if sinks != [SINK] or sources != [f"{SINK}.monitor"]:
                    raise ProtocolError("isolated audio server exposes an unexpected device")
                preflight = record(artifacts / "monitor-preflight.pcm", environment, stimulus=test_tone())
                if preflight["peak"] < 200 or preflight["signal_samples"] < RATE // 4:
                    raise ProtocolError("isolated audio monitor could not capture its test signal")
                if list_devices("sink-inputs", environment):
                    raise ProtocolError("isolated audio test stream remained attached")
                yield environment
            finally:
                for process in reversed(services):
                    stop(process)
