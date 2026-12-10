
import serial
import time
import argparse
import io

from pathlib import Path
from datetime import datetime
from PIL import Image

BAUD = 921600
INTERVAL = 15
ROOT = Path("dataset_v2")

SESSIONS = {
    "empty_empty": 20,
    "dry_empty": 30,
    "wet_empty": 30,
    "empty_dry": 30,
    "empty_metal": 30,
    "dry_dry": 30,
    "dry_metal": 30,
    "wet_dry": 30,
    "wet_metal": 30,
}


def connect_camera(port):
    ser = serial.Serial(
        port,
        BAUD,
        timeout=2,
        write_timeout=3
    )

    time.sleep(3)
    ser.reset_input_buffer()

    ser.write(b"PING\n")
    deadline = time.monotonic() + 10

    while time.monotonic() < deadline:
        line = ser.readline().strip()

        if line == b"READY":
            print("ESP32-CAM CONNECTED")
            return ser

    ser.close()
    raise RuntimeError("Camera did not respond to PING")


def capture_image(ser):
    ser.reset_input_buffer()
    ser.write(b"CAPTURE\n")

    deadline = time.monotonic() + 10
    header = None

    while time.monotonic() < deadline:
        line = ser.readline().strip()

        if line.startswith(b"IMG:"):
            header = line.decode("ascii")
            break

        if line.startswith(b"ERROR:"):
            raise RuntimeError(line.decode(errors="replace"))

    if header is None:
        raise RuntimeError("No image header received")

    size, width, height = map(
        int, header[4:].split(",")
    )

    if not 0 < size <= 1000000:
        raise RuntimeError("Invalid image size")

    data = bytearray()
    deadline = time.monotonic() + 15

    while len(data) < size:
        if time.monotonic() > deadline:
            raise RuntimeError("Image transfer timed out")

        chunk = ser.read(size - len(data))
        data.extend(chunk)

    if not data.startswith(b"\xff\xd8"):
        raise RuntimeError("Invalid JPEG start")

    if not data.endswith(b"\xff\xd9"):
        raise RuntimeError("Invalid JPEG end")

    image = Image.open(io.BytesIO(data))
    image.load()

    if image.size != (width, height):
        raise RuntimeError("Image dimensions mismatch")

    return bytes(data)


def countdown(seconds):
    deadline = time.monotonic() + seconds

    while time.monotonic() < deadline:
        remaining = max(
            1, int(deadline - time.monotonic() + 0.999)
        )

        print(
            f"\rNext capture in {remaining:02d}s ",
            end="",
            flush=True
        )

        time.sleep(
            min(1, max(0, deadline - time.monotonic()))
        )

    print("\rCapturing image...     ")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--port", default="COM9")

    parser.add_argument(
        "--session",
        required=True,
        choices=list(SESSIONS)
    )

    parser.add_argument(
        "--count",
        type=int,
        default=None
    )

    args = parser.parse_args()

    target = (
        args.count
        if args.count is not None
        else SESSIONS[args.session]
    )

    if target < 1:
        parser.error("Count must be positive")

    folder = ROOT / args.session
    folder.mkdir(parents=True, exist_ok=True)

    existing = len(list(folder.glob("*.jpg")))
    captured = existing

    print("\n========== DATASET COLLECTION ==========")
    print(f"Session:  {args.session}")
    print(f"Target:   {target}")
    print(f"Existing: {existing}")
    print(f"Interval: {INTERVAL} seconds")
    print(f"Folder:   {folder.resolve()}")
    print("========================================")

    if captured >= target:
        print("Session already complete.")
        return

    ser = connect_camera(args.port)

    try:
        input("\nArrange the waste and press ENTER...")

        next_capture = time.monotonic() + INTERVAL

        while captured < target:

            countdown(
                max(0, next_capture - time.monotonic())
            )

            try:
                # Discard potentially stale frame
                capture_image(ser)

                # Receive fresh frame
                jpeg = capture_image(ser)

                stamp = datetime.now().strftime(
                    "%Y%m%d_%H%M%S_%f"
                )

                filename = (
                    folder /
                    f"{args.session}_{stamp}.jpg"
                )

                filename.write_bytes(jpeg)

                captured += 1

                print(
                    f"[{captured}/{target}] "
                    f"Saved: {filename.name}"
                )

            except Exception as error:
                print(f"CAPTURE FAILED: {error}")

            next_capture += INTERVAL

            if next_capture < time.monotonic():
                next_capture = time.monotonic() + INTERVAL

    except KeyboardInterrupt:
        print("\nCollection stopped by user.")

    finally:
        ser.close()

    print("\n========== SESSION SUMMARY ==========")
    print(f"Session: {args.session}")
    print(f"Total images: {captured}/{target}")
    print(f"New images: {captured - existing}")
    print(f"Saved in: {folder.resolve()}")


if __name__ == "__main__":
    main()
