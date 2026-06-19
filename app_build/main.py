import subprocess
import sys
import os
import time

BASE_DIR = os.path.dirname(__file__)


def main():
    admin_proc = subprocess.Popen(
        [sys.executable, os.path.join(BASE_DIR, "admin", "app.py")],
        cwd=BASE_DIR,
    )
    time.sleep(0.5)
    frontend_proc = subprocess.Popen(
        [sys.executable, os.path.join(BASE_DIR, "frontend", "app.py")],
        cwd=BASE_DIR,
    )

    try:
        while True:
            if admin_proc.poll() is not None:
                break
            if frontend_proc.poll() is not None:
                break
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for p in [admin_proc, frontend_proc]:
            if p.poll() is None:
                p.terminate()
        admin_proc.wait(timeout=3)
        frontend_proc.wait(timeout=3)


if __name__ == "__main__":
    main()
