import subprocess
import sys
import threading
import time
import webbrowser

import uvicorn

URL = "http://7krgo.local:8765"
PORT = 8765


def listening_pids() -> list[str]:
    result = subprocess.run(
        ["netstat", "-ano"],
        capture_output=True,
        text=True,
        check=False,
    )
    needle = f"127.0.0.1:{PORT}"
    pids: list[str] = []
    for line in result.stdout.splitlines():
        if needle in line and "LISTENING" in line:
            pid = line.split()[-1]
            if pid not in pids:
                pids.append(pid)
    return pids


def stop() -> None:
    pids = listening_pids()
    if not pids:
        print("The gear optimizer is not running.")
        return
    for pid in pids:
        subprocess.run(["taskkill", "/PID", pid, "/F"], check=False)
    print("Stopped the gear optimizer.")


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "stop":
        stop()
        return

    def open_browser() -> None:
        time.sleep(0.8)
        webbrowser.open(URL)

    threading.Thread(target=open_browser, daemon=True).start()
    uvicorn.run("app.server:app", host="127.0.0.1", port=PORT, reload=False)


if __name__ == "__main__":
    main()
