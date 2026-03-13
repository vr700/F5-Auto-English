from __future__ import annotations

import queue
import threading
import time
import traceback
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

import soundfile as sf


JobProcessor = Callable[[str], tuple[int, object]]


@dataclass
class QueueJob:
    id: int
    text: str
    timestamp: str
    status: str = "pending"
    output_file: str = ""
    error: str = ""
    created_at: float = field(default_factory=time.time)


class QueueManager:
    def __init__(self, output_dir: Path):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self._queue: queue.Queue[int] = queue.Queue()
        self._jobs: list[QueueJob] = []
        self._job_by_id: dict[int, QueueJob] = {}
        self._next_job_id = 1

        self._processor: JobProcessor | None = None
        self._lock = threading.Lock()
        self._running_event = threading.Event()
        self._shutdown_event = threading.Event()
        self._active_job_id: int | None = None
        self._discard_active_result = False

        self._worker_thread = threading.Thread(target=self._worker_loop, name="tts-queue-worker", daemon=True)
        self._worker_thread.start()

    def add_job(self, text: str) -> QueueJob:
        clean_text = (text or "").strip()
        if not clean_text:
            raise ValueError("Text cannot be empty.")

        with self._lock:
            job = QueueJob(
                id=self._next_job_id,
                text=clean_text,
                timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            )
            self._next_job_id += 1
            self._jobs.append(job)
            self._job_by_id[job.id] = job
            self._queue.put(job.id)
            return job

    def start(self, processor: JobProcessor) -> None:
        with self._lock:
            self._processor = processor
            self._running_event.set()

    def stop(self) -> None:
        self._running_event.clear()

    def clear_all(self) -> str:
        self._running_event.clear()
        with self._lock:
            active = self._active_job_id is not None
            self._discard_active_result = active

            while True:
                try:
                    self._queue.get_nowait()
                    self._queue.task_done()
                except queue.Empty:
                    break

            cleared = len(self._jobs)
            self._jobs.clear()
            self._job_by_id.clear()

        if active:
            return f"Queue cleared ({cleared} items). Active job was cancelled."
        return f"Queue cleared ({cleared} items)."

    def shutdown(self) -> None:
        self._running_event.clear()
        self._shutdown_event.set()

    def is_running(self) -> bool:
        return self._running_event.is_set()

    def snapshot(self) -> list[dict[str, str]]:
        with self._lock:
            rows = []
            for job in self._jobs:
                rows.append(
                    {
                        "id": str(job.id),
                        "timestamp": job.timestamp,
                        "status": job.status,
                        "output_file": job.output_file,
                        "text": job.text,
                        "error": job.error,
                    }
                )
            return rows

    def _next_output_path(self) -> Path:
        base = self.output_dir / "default.wav"
        if not base.exists():
            return base

        idx = 1
        while True:
            candidate = self.output_dir / f"default{idx}.wav"
            if not candidate.exists():
                return candidate
            idx += 1

    def _worker_loop(self) -> None:
        while not self._shutdown_event.is_set():
            if not self._running_event.is_set():
                time.sleep(0.1)
                continue

            try:
                job_id = self._queue.get(timeout=0.25)
            except queue.Empty:
                time.sleep(0.1)
                continue

            if not self._running_event.is_set():
                self._queue.put(job_id)
                self._queue.task_done()
                time.sleep(0.1)
                continue

            with self._lock:
                job = self._job_by_id.get(job_id)
                processor = self._processor
                if job is None:
                    self._queue.task_done()
                    continue
                job.status = "processing"
                job.error = ""
                self._active_job_id = job_id

            try:
                if processor is None:
                    raise RuntimeError("No queue processor is configured.")

                sample_rate, waveform = processor(job.text)
                with self._lock:
                    should_discard = self._discard_active_result or job_id not in self._job_by_id
                    if not should_discard:
                        output_path = self._next_output_path()

                if should_discard:
                    continue

                sf.write(str(output_path), waveform, sample_rate)

                with self._lock:
                    if job_id in self._job_by_id:
                        job.status = "finished"
                        job.output_file = str(output_path)
            except Exception as exc:
                tb = traceback.format_exc()
                print(f"[QueueWorker] Job {job_id} failed:\n{tb}", flush=True)
                with self._lock:
                    if job_id in self._job_by_id:
                        job.status = "failed"
                        job.error = f"{type(exc).__name__}: {exc}"
            finally:
                with self._lock:
                    if self._active_job_id == job_id:
                        self._active_job_id = None
                    self._discard_active_result = False
                self._queue.task_done()
