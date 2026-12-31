"""Check one inotify instance and watch per K3s server without touching host paths."""

import ctypes
import errno
import json
import os
import resource
import sys
from contextlib import ExitStack
from pathlib import Path


def check_capacity(count: int) -> dict[str, int | str]:
    if not 1 <= count <= 3:
        raise ValueError("Expected one to three servers")
    libc = ctypes.CDLL(None, use_errno=True)
    state: dict[str, int | str] = {
        "uid": os.getuid(),
        "max_user_instances": int(Path("/proc/sys/fs/inotify/max_user_instances").read_text()),
        "max_user_watches": int(Path("/proc/sys/fs/inotify/max_user_watches").read_text()),
        "nofile": resource.getrlimit(resource.RLIMIT_NOFILE)[0],
        "required": count,
        "available_at_least": 0,
    }
    with ExitStack() as stack:
        for index in range(count):
            fd = libc.inotify_init1(os.O_CLOEXEC)
            if fd < 0:
                code = ctypes.get_errno()
                state["status"] = "inotify_init1"
                state["error"] = errno.errorcode[code]
                if code == errno.EMFILE:
                    try:
                        os.close(os.open(os.devnull, os.O_RDONLY))
                    except OSError:
                        state["status"] = "process_fd_limit"
                    else:
                        state["status"] = "uid_instance_limit"
                return state
            stack.callback(os.close, fd)
            if libc.inotify_add_watch(fd, b"/tmp", 2) < 0:  # IN_MODIFY in the private container
                state.update(status="inotify_add_watch", error=errno.errorcode[ctypes.get_errno()])
                return state
            state["available_at_least"] = index + 1
    state["status"] = "ready"
    return state


if __name__ == "__main__":
    result = check_capacity(int(sys.argv[1]))
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(0 if result["status"] == "ready" else 1)
