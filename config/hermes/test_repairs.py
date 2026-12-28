"""Exercise the repair boundaries against disposable workspaces and fake services."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import monitor
import nova_cache as cache


class CacheTests(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(cache, "NOVA", base))
        self.free = self.enterContext(patch.object(cache, "free_bytes", return_value=32 * cache.GIB))
        self.primary = base / "workspaces" / ("a" * 64)
        self.primary.mkdir(parents=True)

    def crate(self, index=0):
        (self.primary / f"{index}.lock").touch()
        workspace = self.primary if not index else self.primary.with_name(f"{self.primary.name}-{index}")
        target = workspace / "src/target"
        crate = target / "debug/incremental/test-123456789abcd"
        crate.mkdir(parents=True)
        (crate / "s-session.lock").touch()
        (crate / "s-session").mkdir()
        (crate / "s-session/output.o").write_bytes(b"x" * 8192)
        (target / "CACHEDIR.TAG").write_text("Signature: 8a477f597d28d172789f06886806bc55\n")
        (workspace / "files.json").write_text('["Cargo.toml"]')
        os.utime(workspace / "files.json", (1, 1))
        os.utime(crate, (1, 1))
        return crate

    def test_only_idle_unlocked_replica_caches_are_eligible(self):
        primary, busy, recent, linked, tracked = [self.crate(i) for i in range(5)]
        os.utime(recent)
        linked.parents[1].rename(cache.NOVA / "external")
        linked.parents[1].symlink_to(cache.NOVA / "external")
        manifest = tracked.parents[4] / "files.json"
        manifest.write_text('["target/debug/incremental/test-123456789abcd/s-session/output.o"]')
        os.utime(manifest, (1, 1))
        with cache.locked(self.primary / "1.lock"):
            self.assertEqual(cache.scan(False)["crate_caches"], 1)
            self.assertTrue(primary.exists())
            self.assertEqual(cache.scan(True)["crate_caches"], 1)
        self.assertFalse(primary.exists())
        self.assertTrue((self.primary / "files.json").exists())
        for untouched in (busy, recent, linked, tracked):
            self.assertTrue(untouched.exists())

    def test_watermarks_protect_warm_builds(self):
        first, second = self.crate(), self.crate(1)
        self.free.return_value = 40 * cache.GIB
        cache.scan(True)
        self.assertTrue(first.exists() and second.exists())
        self.free.side_effect = lambda: (32 if first.exists() else 48) * cache.GIB
        cache.scan(True)
        self.assertFalse(first.exists())
        self.assertTrue(second.exists())


class MonitorTests(unittest.TestCase):
    def setUp(self):
        run_dir = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(monitor, "RUN_DIR", Path(run_dir).resolve()))
        self.enterContext(patch.object(monitor.time, "sleep"))
        self.probe = self.enterContext(patch.object(monitor, "healthy"))
        self.run = self.enterContext(patch.object(monitor.subprocess, "run"))

    def test_healthy_or_transient_failure_does_not_restart(self):
        self.probe.side_effect = [True, False, True]
        monitor.recover("stardust")
        monitor.recover("node_exporter")
        self.run.assert_not_called()

    def test_restarts_only_named_job_then_checks_health_and_throttles(self):
        self.probe.side_effect = [False, False, False, True, False]
        self.run.return_value.returncode = 0
        self.assertTrue(monitor.recover("stardust")["healthy"])
        self.assertFalse(monitor.recover("stardust")["healthy"])
        self.run.assert_called_once()
        self.assertEqual(self.run.call_args.args[0], [
            "/bin/launchctl", "kickstart", "-k", "system/com.ch55secake.stardust",
        ])
        with self.assertRaises(KeyError):
            monitor.recover("sshd")


if __name__ == "__main__":
    unittest.main()
