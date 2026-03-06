from __future__ import annotations

import queue
import threading
import time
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

            try:
                if processor is None:
                    raise RuntimeError("No queue processor is configured.")

                sample_rate, waveform = processor(job.text)
                with self._lock:
                    output_path = self._next_output_path()
                sf.write(str(output_path), waveform, sample_rate)

                with self._lock:
                    job.status = "finished"
                    job.output_file = str(output_path)
            except Exception as exc:                
                with self._lock:
                    job.status = "failed"
                    job.error = str(exc)
            finally:
                self._queue.task_done()
