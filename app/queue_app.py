from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Callable

import gradio as gr
import numpy as np

from app.script_parser import ParseNarrationSegments
from queue_system.queue_manager import QueueManager

                                                                                  
from f5_tts.infer.infer_gradio import DEFAULT_TTS_MODEL, infer


ROOT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT_DIR / "outputs"

queue_manager = QueueManager(output_dir=OUTPUT_DIR)

CUSTOM_CSS = """
#app-shell {
  max-width: 1280px;
  margin: 0 auto;
}
#top-grid {
  gap: 14px;
}
.panel {
  background: #1f232c;
  border: 1px solid #333842;
  border-radius: 8px;
  padding: 10px;
}
#queue-panel {
  min-height: 560px;
}
#queue-table table {
  table-layout: fixed;
}
#queue-table table th:nth-child(1),
#queue-table table td:nth-child(1) {
  width: 78%;
  white-space: pre-wrap !important;
  word-break: break-word;
}
#queue-table table th:nth-child(2),
#queue-table table td:nth-child(2) {
  width: 22%;
}
#script-panel textarea {
  min-height: 230px !important;
}
#button-row {
  gap: 12px;
}
#button-row .gr-button {
  min-height: 44px;
}
#queue-state-wrap {
  display: none !important;
}
"""


def _build_processor(
    ref_audio_path: str,
    ref_text: str,
    remove_silence: bool,
    cross_fade_duration: float,
    nfe_step: int,
    speed: float,
    randomize_seed: bool,
    seed_value: int,
) -> Callable[[str], tuple[int, object]]:
    state = {"ref_text": ref_text or ""}

    def _process_text(job_text: str) -> tuple[int, object]:
        seed = np.random.randint(0, 2**31 - 1) if randomize_seed else int(seed_value)
        audio_result, _spectrogram, ref_text_out, _used_seed = infer(
            ref_audio_path,
            state["ref_text"],
            job_text,
            DEFAULT_TTS_MODEL,
            remove_silence,
            seed,
            cross_fade_duration=cross_fade_duration,
            nfe_step=nfe_step,
            speed=speed,
            show_info=lambda *_args, **_kwargs: None,
        )
        state["ref_text"] = ref_text_out
        sample_rate, waveform = audio_result
        return sample_rate, waveform

    return _process_text


def _table_rows() -> list[list[str]]:
    rows = []
    for item in queue_manager.snapshot():
        rows.append(
            [
                item["text"],
                item["status"],
            ]
        )
    return rows


def _queue_state_text() -> str:
    running = "running" if queue_manager.is_running() else "stopped"
    pending = sum(1 for item in queue_manager.snapshot() if item["status"] == "pending")
    processing = sum(1 for item in queue_manager.snapshot() if item["status"] == "processing")
    return f"Queue: {running} | pending: {pending} | processing: {processing}"


def add_to_queue(job_text: str, script_mode: bool):
    if script_mode:
        segments = ParseNarrationSegments(job_text or "")
        if not segments:
            return job_text, "No narration text found.", _table_rows(), _queue_state_text()

        added_count = 0
        for segment in segments:
            queue_manager.add_job(segment)
            added_count += 1

        return "", f"Added {added_count} segments.", _table_rows(), _queue_state_text()

    try:
        job = queue_manager.add_job(job_text)
        message = f"Added job #{job.id} to queue."
    except ValueError as exc:
        message = str(exc)
    return "", message, _table_rows(), _queue_state_text()


def start_queue(
    ref_audio_path: str,
    ref_text: str,
    remove_silence: bool,
    cross_fade_duration: float,
    nfe_step: float,
    speed: float,
    randomize_seed: bool,
    seed_value: float,
):
    if not ref_audio_path:
        return "Reference audio is required before starting the queue.", _table_rows(), _queue_state_text()

    processor = _build_processor(
        ref_audio_path=ref_audio_path,
        ref_text=ref_text or "",
        remove_silence=bool(remove_silence),
        cross_fade_duration=float(cross_fade_duration),
        nfe_step=int(nfe_step),
        speed=float(speed),
        randomize_seed=bool(randomize_seed),
        seed_value=int(seed_value),
    )
    queue_manager.start(processor)
    return "Queue started.", _table_rows(), _queue_state_text()


def stop_queue():
    queue_manager.stop()
    return "Queue stopped. Current running item will finish; pending items stay queued.", _table_rows(), _queue_state_text()


def empty_queue():
    message = queue_manager.clear_all()
    return message, _table_rows(), _queue_state_text()


def refresh_queue_view():
    return _table_rows(), _queue_state_text()


def _open_in_file_explorer(path: Path) -> None:
    target = str(path.resolve())
    if sys.platform.startswith("win"):
        os.startfile(target)
        return
    if sys.platform == "darwin":
        subprocess.Popen(["open", target])
        return
    subprocess.Popen(["xdg-open", target])


def open_outputs_folder():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    _open_in_file_explorer(OUTPUT_DIR)
    return f"Opened outputs folder: {OUTPUT_DIR}"


def create_app() -> gr.Blocks:
    with gr.Blocks(title="F5 Auto English Queue", elem_id="app-shell") as demo:
        with gr.Row(elem_id="top-grid", equal_height=True):
            with gr.Column(scale=5):
                with gr.Group(elem_classes="panel"):
                    ref_audio_input = gr.Audio(label="Reference Audio", type="filepath")

                with gr.Group(elem_classes="panel"):
                    ref_text_input = gr.Textbox(
                        label="Reference Text (optional)",
                        lines=3,
                        placeholder="Leave blank to auto-transcribe from reference audio.",
                    )

                with gr.Group(elem_classes="panel"):
                    cross_fade_duration_input = gr.Slider(
                        label="Cross-Fade Duration (s)",
                        minimum=0.0,
                        maximum=1.0,
                        value=0.3,
                        step=0.01,
                    )
                    speed_input = gr.Slider(label="Speed", minimum=0.3, maximum=2.0, value=1.0, step=0.1)
                    remove_silence_input = gr.Checkbox(label="Remove Silence", value=False)

                                                                                                 
                nfe_step_input = gr.Slider(label="NFE Steps", minimum=4, maximum=64, value=32, step=2, visible=False)
                randomize_seed_input = gr.Checkbox(label="Randomize Seed", value=True, visible=False)
                seed_input = gr.Number(label="Seed", value=0, precision=0, visible=False)

            with gr.Column(scale=5):
                with gr.Group(elem_classes="panel", elem_id="queue-panel"):
                    queue_table = gr.Dataframe(
                        headers=["text", "status"],
                        value=_table_rows(),
                        datatype=["str", "str"],
                        interactive=False,
                        wrap=True,
                        label="Queue",
                        elem_id="queue-table",
                    )

        with gr.Group(elem_classes="panel", elem_id="script-panel"):
            text_input = gr.Textbox(label="Text Input", lines=10, placeholder="Paste text and click Add to Queue.")
            script_mode_checkbox = gr.Checkbox(
                label="Script mode (supports % image % and & sfx &)",
                value=True,
            )
            status_message = gr.Textbox(label="Action Status", value="", interactive=False)

            with gr.Row(elem_id="queue-state-wrap"):
                queue_state = gr.Textbox(label="Queue State", value=_queue_state_text(), interactive=False)

        with gr.Row(elem_id="button-row"):
            add_btn = gr.Button("Add to Queue", variant="primary")
            start_btn = gr.Button("Start Queue")
            stop_btn = gr.Button("Stop Queue")
            empty_queue_btn = gr.Button("Empty Queue")
            open_outputs_btn = gr.Button("Open Outputs Folder")

        add_btn.click(
            add_to_queue,
            inputs=[text_input, script_mode_checkbox],
            outputs=[text_input, status_message, queue_table, queue_state],
        )
        start_btn.click(
            start_queue,
            inputs=[
                ref_audio_input,
                ref_text_input,
                remove_silence_input,
                cross_fade_duration_input,
                nfe_step_input,
                speed_input,
                randomize_seed_input,
                seed_input,
            ],
            outputs=[status_message, queue_table, queue_state],
        )
        stop_btn.click(
            stop_queue,
            inputs=[],
            outputs=[status_message, queue_table, queue_state],
        )
        empty_queue_btn.click(
            empty_queue,
            inputs=[],
            outputs=[status_message, queue_table, queue_state],
            queue=False,
        )
        open_outputs_btn.click(
            open_outputs_folder,
            inputs=[],
            outputs=[status_message],
            queue=False,
        )

        demo.load(
            refresh_queue_view,
            inputs=[],
            outputs=[queue_table, queue_state],
            queue=False,
        )

        if hasattr(gr, "Timer"):
            refresh_timer = gr.Timer(value=1.0, active=True)
            refresh_timer.tick(
                refresh_queue_view,
                inputs=[],
                outputs=[queue_table, queue_state],
                queue=False,
                show_progress="hidden",
            )
        else:
            gr.Markdown("Auto-refresh not available in this Gradio version. Use Refresh button.")

    return demo
