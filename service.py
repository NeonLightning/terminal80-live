"""Render a fictional retro console using generated local scene data."""

import random
import time

import xbmc
import xbmcgui


LOG = "Terminal80.LiveLog"
STATUS = "Terminal80.LiveStatus"
BACKDROP = "Terminal80.LiveBackdrop"
LOG_INTERVAL = 0.105
BACKDROP_INTERVAL = 0.733
PROJECTS = ("SIGNAL", "RELAY", "SPECTRE", "PHANTOM", "VECTOR", "GHOST")
CHANNELS = ("UPLINK", "REPLAY", "DECODE", "TRACE")
PROMPT_COLOR = "TerminalLivePrompt"


def bright(text):
    return f"[COLOR={PROMPT_COLOR}]{text}[/COLOR]"


def hex_bytes(rng, count):
    return " ".join(f"{rng.randrange(256):02X}" for _ in range(count))


def new_scene(rng):
    return {
        "node": f"{rng.choice(PROJECTS)}-{rng.randrange(1, 100):02d}",
        "channel": rng.choice(CHANNELS),
        "address": rng.randrange(0x1000, 0xFFA0, 16),
        "key": rng.randrange(0x10, 0xFF),
    }


def make_scene(rng, scene):
    node, channel, origin, key = (scene[name] for name in ("node", "channel", "address", "key"))
    prompt = f"OP/{node.lower()}>"
    trace = [
        bright(f"{prompt} trace {channel.lower()}.fixture"),
        " OFFSET   BLOCK DATA                                      FLAGS",
    ]
    for index in range(rng.randrange(3, 8)):
        flags = rng.choice(("IDLE", "SYNC", "PASS", "LOCK"))
        size = rng.choice((4, 6, 8, 12, 16, 20))
        data = hex_bytes(rng, size)
        suffix = rng.choice(("", f"  / {flags}", f"  {flags} : {size}B"))
        trace.append(f" {origin + index * 16:04X}     {data}{suffix}")
    edit = [
        bright(f"{prompt} asm patch-{key:02x}.s"),
        f" {origin:04X}  LDA #${key:02X}       ; load fixture mask",
        f" {origin + 2:04X}  EOR ${origin + 0x20:04X}",
        f" {origin + 5:04X}  STA ${origin + 0x40:04X}",
        f" {origin + 8:04X}  RTS",
        rng.choice((" OK", " 4 ops emitted", " assembler: reloc table sealed / image queued")),
    ]
    if rng.randrange(3) == 0:
        result = [
            bright(f"{prompt} replay --single-step"),
            "  !! FRAME DROPPED :: rewind buffer",
            f"  PC <- ${origin:04X}        RETRY 02",
            bright("  > FRAME REBUILT / CHECKSUM MATCH"),
        ]
    else:
        result = [
            bright(f"{prompt} link --loopback {node.lower()}"),
            f"  RX[{rng.randrange(128, 1024):04d}] TX[{rng.randrange(128, 1024):04d}]  " + hex_bytes(rng, 8),
            bright(rng.choice(("  > LOCK", "  > CARRIER LOCK  /  SESSION OPEN",
                               "  > SESSION OPEN / BUFFER READY / ROUTE CONFIRMED"))),
        ]
    sections = rng.choice(((trace, edit, result), (edit, result, trace), (trace, result), (edit, trace)))
    return [line for section in sections for line in (*section, " ")]


def make_status(rng, scene):
    level = rng.randrange(4, 19)
    rows = [
        bright("     T E R M I N A L  /  8 0"),
        "================================",
        f" NODE       {scene['node']}",
        f" CHANNEL    {scene['channel']}",
        f" PC         ${scene['address']:04X}",
        f" MASK       ${scene['key']:02X}",
        " ",
        " SIGNAL  [" + "#" * level + "." * (18 - level) + "]",
        f" RX {rng.randrange(1024, 16384):05d}       TX {rng.randrange(1024, 16384):05d}",
        " ",
        f" BUS 00    {hex_bytes(rng, 6)}",
        f" BUS 01    {hex_bytes(rng, 6)}",
        f" BUS 02    {hex_bytes(rng, 6)}",
        "================================",
        bright(" // LOCAL SIMULATION"),
    ]
    return "[CR]".join(rows)


def backdrop_line(rng):
    offset = rng.randrange(0x10000)
    blocks = "  ".join(hex_bytes(rng, rng.randrange(4, 10))
                        for _ in range(rng.randrange(1, 5)))
    return " " * rng.randrange(0, 18) + f"{offset:04X}  {blocks}"


class TextStream:
    """Publish the next frame through the hidden skin control before swapping."""

    def __init__(self, home, name, rows, interval):
        self.home = home
        self.name = name
        self.rows = rows
        self.interval = interval
        self.lane = "B"
        self.next_at = 0

    def publish(self, now):
        self.lane = "A" if self.lane == "B" else "B"
        self.home.setProperty(self.name + self.lane, "[CR]".join(self.rows))
        self.home.setProperty(self.name + "Phase", self.lane)
        self.next_at = now + self.interval

    def clear(self):
        self.home.clearProperty(self.name + "Phase")
        self.home.clearProperty(self.name + "A")
        self.home.clearProperty(self.name + "B")


def main():
    monitor = xbmc.Monitor()
    home = xbmcgui.Window(10000)
    rng = random.Random()
    queued = []
    scene = None

    def next_line():
        nonlocal scene
        if not queued:
            scene = new_scene(rng)
            queued.extend(make_scene(rng, scene))
        return queued.pop(0)

    log = None
    backdrop = None
    status_at = 0
    try:
        while not monitor.abortRequested():
            active = (xbmc.getSkinDir() == "skin.terminal80"
                      and xbmc.getCondVisibility("Skin.HasSetting(TerminalLive) + !Player.HasVideo"))
            now = time.monotonic()
            if active and log is None:
                log = TextStream(home, LOG, [next_line() for _ in range(34)], LOG_INTERVAL)
                backdrop = TextStream(home, BACKDROP,
                                      [backdrop_line(rng) for _ in range(51)], BACKDROP_INTERVAL)
                backdrop.publish(now)
                log.publish(now)
            elif active:
                if now >= log.next_at:
                    log.rows = log.rows[1:] + [next_line()]
                    log.publish(now)
                if now >= backdrop.next_at:
                    backdrop.rows = [backdrop_line(rng)] + backdrop.rows[:-1]
                    backdrop.publish(now)
            elif log is not None:
                log.clear()
                backdrop.clear()
                home.clearProperty(STATUS)
                log = backdrop = None
                queued.clear()

            if active and now >= status_at:
                home.setProperty(STATUS, make_status(rng, scene))
                status_at = now + 0.8
            wait = 1
            if active:
                deadline = min(log.next_at, backdrop.next_at, status_at)
                wait = max(0.001, deadline - time.monotonic())
            if monitor.waitForAbort(wait):
                break
    finally:
        if log is not None:
            log.clear()
            backdrop.clear()
        home.clearProperty(STATUS)


if __name__ == "__main__":
    main()
