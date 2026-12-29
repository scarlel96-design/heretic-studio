"""Check cancellation with bounded threads and synthetic jobs."""

import faulthandler
import sys
import threading
import time
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from backend.app import app
from backend.runner import JobManager, _JobState
from backend.schemas import HereticConfigRequest


LIMIT = 2


class JobCancellation(unittest.TestCase):
    def setUp(self):
        self.manager = JobManager()
        self.config = HereticConfigRequest(model="synthetic/model")

    def job(self, **kwargs):
        job = _JobState(job_id="fixture", **kwargs)
        self.manager._jobs[job.job_id] = job
        return job

    def bounded(self, *calls):
        results = [None] * len(calls)
        errors = []

        def run(i, call):
            try:
                results[i] = call()
            except Exception as exc:
                errors.append(exc)

        threads = [threading.Thread(target=run, args=(i, call), daemon=True)
                   for i, call in enumerate(calls)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(LIMIT)
            if thread.is_alive():
                faulthandler.dump_traceback()
                self.fail("Fixture thread did not finish")
        if errors:
            raise errors[0]
        return results

    def cancel(self, job):
        return self.manager.cancel_job(job.job_id)

    def test_d01_completed(self):
        job = self.job(status="completed", exit_code=0, finished_at="original")
        before = self.manager.get_status(job.job_id)
        self.assertEqual(self.bounded(lambda: self.cancel(job)), [before])

    def test_d02_running(self):
        process = Mock()
        process.poll.return_value = None
        terminate_entered, release = threading.Event(), threading.Event()

        def wait_for_fixture(timeout):
            terminate_entered.set()
            if not release.wait(5):
                raise AssertionError("Cancellation did not return before process cleanup")

        process.wait.side_effect = wait_for_fixture
        job = self.job(proc=process)
        try:
            result, = self.bounded(lambda: self.cancel(job))
            self.assertEqual(result.status, "cancelled")
            self.assertIsNotNone(result.finished_at)
            self.assertTrue(terminate_entered.wait(LIMIT))
            process.terminate.assert_called_once()
        finally:
            release.set()

    def test_d03_cancel_during_spawn(self):
        process = Mock(stdout=None, pid=123)
        process.poll.return_value = None
        process.wait.return_value = 1
        spawning, release = threading.Event(), threading.Event()

        def spawn(*args, **kwargs):
            spawning.set()
            self.assertTrue(release.wait(LIMIT))
            return process

        job = self.job()

        def cancel_during_spawn():
            try:
                self.assertTrue(spawning.wait(LIMIT))
                return self.cancel(job)
            finally:
                release.set()

        with patch("backend.runner.subprocess.Popen", side_effect=spawn):
            _, result = self.bounded(lambda: self.manager._run_subprocess(job), cancel_during_spawn)
        self.assertEqual(result.status, "cancelled")
        process.terminate.assert_called_once()
        self.assertEqual(self.manager.get_status(job.job_id).finished_at, result.finished_at)

    def test_d04_failed(self):
        job = self.job(status="failed", exit_code=127, error="fixture", finished_at="original")
        before = self.manager.get_status(job.job_id)
        self.assertEqual(self.bounded(lambda: self.cancel(job)), [before])

    def test_d05_cancelled(self):
        job = self.job()
        first, = self.bounded(lambda: self.cancel(job))
        self.assertEqual(self.bounded(lambda: self.cancel(job)), [first])

    def test_d06_completion_race_100_times(self):
        for _ in range(100):
            job = self.job()
            start = threading.Barrier(2, timeout=LIMIT)

            def complete():
                start.wait()
                self.manager._run_dry(job, self.config)

            def cancel():
                start.wait()
                return self.cancel(job)

            _, result = self.bounded(complete, cancel)
            actual = self.manager.get_status(job.job_id)
            self.assertIn(result.status, {"cancelled", "completed"})
            self.assertEqual((actual.status, actual.finished_at),
                             (result.status, result.finished_at))
            if result.status == "completed":
                self.assertEqual(actual.exit_code, 0)

    def test_d07_many_cancel_100_times(self):
        for _ in range(100):
            job = self.job()
            start = threading.Barrier(4, timeout=LIMIT)

            def cancel():
                start.wait()
                return self.cancel(job)

            results = self.bounded(cancel, cancel, cancel, cancel)
            self.assertEqual(results, [results[0]] * 4)
            self.assertEqual(results[0].status, "cancelled")
            self.assertEqual(sum("Cancellation requested" in line for line in job.logs), 1)

    def test_d08_start_after_cancellation_cleanup(self):
        job = self.job()
        self.manager._active_job_id = job.job_id
        self.bounded(lambda: self.cancel(job))
        with self.assertRaises(RuntimeError):
            self.manager.start_job(self.config, dry_run=True)
        self.bounded(lambda: self.manager._run_dry(job, self.config))
        result, = self.bounded(lambda: self.manager.start_job(self.config, dry_run=True))
        self.assertNotEqual(result.job_id, job.job_id)

    def test_d09_unknown(self):
        with self.assertRaises(KeyError):
            self.bounded(lambda: self.manager.cancel_job("missing"))

    def test_d10_cancel_during_cleanup(self):
        job = self.job(status="completed", exit_code=0, finished_at="original")
        self.manager._active_job_id = job.job_id
        start = threading.Barrier(2, timeout=LIMIT)

        def cleanup():
            start.wait()
            self.manager._cleanup_job_resources(job)

        def cancel():
            start.wait()
            return self.cancel(job)

        _, result = self.bounded(cleanup, cancel)
        self.assertEqual((result.status, result.exit_code), ("completed", 0))
        self.assertIsNone(self.manager._active_job_id)

    def test_d10_lifespan_waits_for_active_worker(self):
        job = self.job()
        self.manager._active_job_id = job.job_id
        process = Mock(stdout=None, pid=123)
        process.poll.return_value = None
        entered, terminated = threading.Event(), threading.Event()
        process.terminate.side_effect = terminated.set

        def wait(timeout=None):
            entered.set()
            if not terminated.wait(LIMIT):
                raise AssertionError("Lifespan did not cancel the child")
            return 1

        process.wait.side_effect = wait
        with patch("backend.app.job_manager", self.manager):
            with patch("backend.runner.subprocess.Popen", return_value=process):
                with TestClient(app):
                    worker = threading.Thread(target=self.manager._run_subprocess, args=(job,),
                                              daemon=True)
                    worker.start()
                    self.assertTrue(entered.wait(LIMIT))
        worker.join(LIMIT)
        self.assertFalse(worker.is_alive())
        self.assertEqual(self.manager.get_status(job.job_id).status, "cancelled")
        process.terminate.assert_called_once()

    def test_real_subprocess_cancel_no_orphan_and_sse_closes(self):
        """Real OS subprocess test: cancel terminates live child, cleans active lock, and closes SSE stream."""
        argv = [sys.executable, "-u", "-c", "import time; print('STARTED_REAL_PROC', flush=True); time.sleep(30)"]
        job = _JobState(job_id="real-proc-cancel", argv=argv)
        self.manager._jobs[job.job_id] = job
        self.manager._active_job_id = job.job_id
        worker = threading.Thread(target=self.manager._run_subprocess, args=(job,), daemon=True)
        worker.start()

        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            with job.lock:
                if job.proc is not None and any("STARTED_REAL_PROC" in l for l in job.logs):
                    break
            time.sleep(0.05)
        self.assertIsNotNone(job.proc, "Real subprocess did not start in time")
        proc = job.proc

        res = self.manager.cancel_job(job.job_id)
        self.assertEqual(res.status, "cancelled")
        self.assertTrue(job.cleanup_done.wait(8.0), "Real subprocess cleanup did not complete")
        worker.join(5.0)
        self.assertFalse(worker.is_alive())
        self.assertIsNotNone(proc.poll(), "Cancelled OS subprocess remained alive (orphan)")
        self.assertIsNone(self.manager._active_job_id)

        sse_events = list(self.manager.stream_logs(job.job_id))
        self.assertTrue(any("STARTED_REAL_PROC" in ev for ev in sse_events))
        self.assertTrue(sse_events[-1].startswith("event: done\ndata: cancelled"))


if __name__ == "__main__":
    unittest.main()
