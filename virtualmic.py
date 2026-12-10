"""Virtual microphone (PulseAudio/PipeWire, Linux only)."""
import os
import subprocess
import sys

MIC_SINK = "virtual-sink"
MIC_SOURCE = "virtual-mic"
MIC_DESCRIPTION = "🎤"


def _pactl(*args):
    return subprocess.run(["pactl", *args], stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, text=True,
                          env={**os.environ, "LC_ALL": "C"})


def find_module_ids(listing, needles):
    """Ids from `pactl list short modules` whose arguments contain a needle."""
    ids = []
    for line in listing.splitlines():
        parts = line.split("\t")
        if len(parts) >= 3 and parts[0].isdigit() \
                and any(n in parts[2] for n in needles):
            ids.append(parts[0])
    return ids


def setup_virtual_mic():
    """Load the virtual microphone. Returns the loaded module ids.

    Linux only. Only removes leftovers of its own sink/source (from a crashed
    previous run), never modules that belong to other applications.
    """
    if not sys.platform.startswith("linux"):
        return []
    try:
        stale = find_module_ids(
            _pactl("list", "short", "modules").stdout or "",
            (f"sink_name={MIC_SINK}", f"source_name={MIC_SOURCE}",
             "media.name=MultiVoice-real-mic"))
        for i in stale:
            _pactl("unload-module", i)
        ids = []
        r = _pactl("load-module", "module-null-sink",
                   f"sink_name={MIC_SINK}", "rate=48000", "channels=2",
                   'sink_properties="device.master_volume=1.0 sink_dont_move=yes"')
        if r.returncode:
            return ids
        ids.append(r.stdout.strip())
        r = _pactl("load-module", "module-remap-source",
                   f"source_name={MIC_SOURCE}",
                   f"master={MIC_SINK}.monitor",
                   f"source_properties=device.description={MIC_DESCRIPTION}")
        if r.returncode == 0:
            ids.append(r.stdout.strip())
        return ids
    except FileNotFoundError:  # pactl not installed
        return []


def teardown_virtual_mic(ids):
    """Unload the modules the app loaded (the source first, then the sink)."""
    for i in reversed(ids):
        try:
            _pactl("unload-module", str(i))
        except OSError:
            pass


def list_real_microphones():
    """Return PulseAudio source names, excluding monitor sources."""
    if not sys.platform.startswith("linux"):
        return []
    try:
        result = _pactl("list", "short", "sources")
        if result.returncode:
            return []
        return [parts[1] for line in result.stdout.splitlines()
                if len(parts := line.split("\t")) > 1
                and not parts[1].endswith(".monitor") and parts[1] != MIC_SOURCE]
    except OSError:
        return []


def default_microphone(sources=None):
    """The system's default input if it is a real microphone, else the first one.

    The first one in pactl's list is often the laptop's second internal input
    (silent), while the user's USB microphone is the system default.
    """
    sources = list_real_microphones() if sources is None else sources
    if not sources:
        return ""
    try:
        result = _pactl("get-default-source")
        default = result.stdout.strip() if not result.returncode else ""
    except OSError:
        default = ""
    return default if default in sources else sources[0]


def setup_real_mic(source, volume):
    """Create an isolated loopback; return its module ID or raise an error."""
    if not source or source == MIC_SOURCE or source.endswith(".monitor"):
        raise ValueError("Invalid microphone")
    result = _pactl("load-module", "module-loopback", f"source={source}",
                    f"sink={MIC_SINK}", "latency_msec=30",
                    "sink_input_properties=media.name=MultiVoice-real-mic")
    if result.returncode or not result.stdout.strip().isdigit():
        raise RuntimeError("Could not create microphone loopback")
    module_id = result.stdout.strip()
    try:
        set_real_mic_volume(module_id, volume)
    except Exception:
        teardown_virtual_mic([module_id])
        raise
    return module_id


def set_real_mic_volume(module_id, volume):
    """Set only the sink input belonging to our loopback module."""
    listing = _pactl("list", "sink-inputs")
    if listing.returncode:
        raise RuntimeError("Could not find microphone loopback")
    import re
    for block in re.split(r"(?m)^Sink Input #", listing.stdout)[1:]:
        lines = block.splitlines()
        if not lines or not lines[0].strip().isdigit():
            continue
        owner = re.search(r"(?m)^\s*Owner Module:\s*(\d+)\s*$", block)
        if owner and owner.group(1) == str(module_id):
            result = _pactl("set-sink-input-volume", lines[0].strip(),
                            f"{max(0, min(100, int(volume)))}%")
            if result.returncode:
                raise RuntimeError("Could not set microphone volume")
            return
    raise RuntimeError("Could not find microphone loopback")


def _windows_listen_enabled(value):
    """Decode the Listen checkbox stored in an MMDevices property."""
    if isinstance(value, int):
        return value in (1, -1, 0xffff)
    if not isinstance(value, bytes) or value[:2] != b"\x0b\x00":  # VT_BOOL
        return False
    # MMDevices can store an 8-byte header before the VARIANT_BOOL field.
    # A serialized TypedPropertyValue has a 4-byte header instead.
    if len(value) == 12:
        return value[8:10] == b"\xff\xff"
    if len(value) == 8:
        return value[4:6] == b"\xff\xff"
    return False


def windows_listen_status():
    """Inspect Windows endpoint properties for listening routed to VB-CABLE.

    None means the registry could not be inspected, rather than inactive.
    """
    if not sys.platform.startswith("win"):
        return None
    try:
        import winreg
        base = r"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio"
        listen = "{24dbb0fc-9311-4b3d-9cf0-18ff155639d4}"
        friendly = "{a45c254e-df1c-4efd-8020-67d146a850e0},14"

        def endpoints(flow):
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base + "\\" + flow) as root:
                for index in range(winreg.QueryInfoKey(root)[0]):
                    guid = winreg.EnumKey(root, index)
                    try:
                        with winreg.OpenKey(root, guid) as endpoint:
                            state, _ = winreg.QueryValueEx(endpoint, "DeviceState")
                        with winreg.OpenKey(root, guid + r"\Properties") as props:
                            values = {}
                            for n in range(winreg.QueryInfoKey(props)[1]):
                                name, value, _ = winreg.EnumValue(props, n)
                                values[name.lower()] = value
                            yield guid.lower(), values, state == 1
                    except OSError:
                        continue

        cables = {guid for guid, values, active in endpoints("Render") if active
                  if "cable input" in str(values.get(friendly, "")).lower()}
        unavailable = not cables
        for _, values, active in endpoints("Capture"):
            target = str(values.get(listen + ",0", "")).lower()
            enabled = values.get(listen + ",1", 0)
            if not active and _windows_listen_enabled(enabled):
                unavailable = True
            if active and _windows_listen_enabled(enabled) and any(guid in target for guid in cables):
                return True
        return "unavailable" if unavailable else False
    except (OSError, ImportError):
        return None
