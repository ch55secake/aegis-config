"""Inspect or trim idle rustc incremental caches as the Nova workspace owner."""

from contextlib import contextmanager
import errno
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import time


NOVA = Path("/Users/oscar/.nova" if sys.platform == "darwin" else "/home/ansible/.nova")
GIB = 1 << 30
LOW = 40 * GIB
TARGET = 48 * GIB
IDLE_SECONDS = 3600
REPLICA = re.compile(r"([0-9a-f]{64})(?:-([1-9][0-9]*))?")
INCREMENTAL = "target/debug/incremental"


def open_path(path, flags):
    # Linux O_NOFOLLOW only checks the final component. Walk from / with
    # directory descriptors so workspace/src and target can't redirect us.
    if hasattr(os, "O_NOFOLLOW_ANY"):
        return os.open(path, flags | os.O_NOFOLLOW_ANY)
    directory = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    parent = os.open("/", directory)
    try:
        for part in path.relative_to("/").parts[:-1]:
            child = os.open(part, directory, dir_fd=parent)
            os.close(parent)
            parent = child
        return os.open(path.name, flags | os.O_NOFOLLOW, dir_fd=parent)
    finally:
        os.close(parent)


def open_file(path):
    return os.fdopen(open_path(path, os.O_RDONLY | os.O_NONBLOCK), "rb")


@contextmanager
def locked(path):
    # Same advisory locks as Nova's worker/storage.go and reservation.go.
    # Never create or replace a missing lock: skip unknown workspace layouts.
    with open_file(path) as file:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def crate_size(parent, name, seen):
    # rustc shares object files between sessions via hard links. Count them once.
    size = 0
    for path, dirs, files, fd in os.fwalk(name, dir_fd=parent):
        if path == name and (
            not all(e.startswith("s-") for e in dirs + files)
            or not any(e.endswith(".lock") for e in files)
        ):
            return 0
        for filename in files:
            info = os.stat(filename, dir_fd=fd, follow_symlinks=False)
            if info.st_nlink > 1:
                if info.st_ino in seen:
                    continue
                seen.add(info.st_ino)
            size += info.st_blocks * 512
    return size


def candidates(workspace, cutoff):
    with open_file(workspace / "files.json") as manifest:
        if os.fstat(manifest.fileno()).st_mtime > cutoff:
            return
        files = json.load(manifest)
        if not isinstance(files, list) or any(
            not isinstance(f, str) or os.path.normpath(f).casefold().startswith(INCREMENTAL) for f in files
        ):
            return

    src = workspace / "src"
    with open_file(src / "target/CACHEDIR.TAG") as tag:
        if tag.readline(80).strip() != b"Signature: 8a477f597d28d172789f06886806bc55":
            return

    parent = open_path(src / INCREMENTAL, os.O_RDONLY | os.O_DIRECTORY)
    try:
        seen = set()
        for name in os.listdir(parent):
            if not re.fullmatch(r"[a-zA-Z0-9_]+-[a-z0-9]{13}", name):
                continue
            info = os.stat(name, dir_fd=parent, follow_symlinks=False)
            if not stat.S_ISDIR(info.st_mode) or info.st_mtime > cutoff:
                continue
            if size := crate_size(parent, name, seen):
                yield parent, name, size
    finally:
        os.close(parent)


def free_bytes():
    return shutil.disk_usage(NOVA).free


def scan(clean):
    before = free_bytes()
    if clean and before >= LOW:
        return {"action": "skipped: sufficient free space", "free_gib": round(before / GIB, 2)}
    if clean and not shutil.rmtree.avoids_symlink_attacks:
        sys.exit("Cleanup requires descriptor-relative deletion")

    cutoff = time.time() - IDLE_SECONDS
    total = count = 0
    base = NOVA / "workspaces"
    workspaces = []
    for workspace in base.iterdir():
        match = REPLICA.fullmatch(workspace.name)
        if match and not workspace.is_symlink() and (workspace / "files.json").is_file():
            # Nova keeps replica N's lock under the primary, not the replica.
            lock = base / match[1] / f"{match[2] or '0'}.lock"
            workspaces.append(((workspace / "files.json").stat().st_mtime, workspace, lock))

    for _, workspace, lock in sorted(workspaces):
        if clean and (before + total >= TARGET or free_bytes() >= TARGET):
            break
        try:
            with locked(lock):
                for parent, name, size in candidates(workspace, cutoff):
                    if clean:
                        if before + total >= TARGET or free_bytes() >= TARGET:
                            break
                        shutil.rmtree(name, dir_fd=parent)
                    total += size
                    count += 1
        except json.JSONDecodeError:
            continue
        except OSError as error:
            if error.errno not in (errno.EWOULDBLOCK, errno.ENOENT, errno.ENOTDIR, errno.ELOOP):
                raise
    return {
        "action": "removed" if clean else "eligible",
        "crate_caches": count,
        "cache_gib": round(total / GIB, 2),
        "free_before_gib": round(before / GIB, 2),
        "free_after_gib": round(free_bytes() / GIB, 2),
    }


if __name__ == "__main__":
    if sys.argv[1:] not in (["status"], ["clean"]):
        sys.exit("Expected status or clean")
    try:
        with locked(NOVA / "storage.lock"):
            result = scan(sys.argv[1] == "clean")
    except BlockingIOError:
        result = {"action": "skipped: Nova storage collector busy"}
    print(json.dumps(result))
