from __future__ import annotations

import argparse
import asyncio
import inspect
import sys


def configure_windows_runtime() -> None:
    if not sys.platform.startswith("win"):
        return

    class _WindowsSelectorPolicyWithResetFilter(asyncio.WindowsSelectorEventLoopPolicy):
        def new_event_loop(self):
            loop = super().new_event_loop()
            previous_handler = loop.get_exception_handler()

            def _filtered_handler(loop, context):
                exc = context.get("exception")
                if isinstance(exc, ConnectionResetError) and getattr(exc, "winerror", None) == 10054:
                    return
                if previous_handler is not None:
                    previous_handler(loop, context)
                else:
                    loop.default_exception_handler(context)

            loop.set_exception_handler(_filtered_handler)
            return loop

    try:
        asyncio.set_event_loop_policy(_WindowsSelectorPolicyWithResetFilter())
        print("[Startup] asyncio_policy=WindowsSelectorEventLoopPolicy")
        print("[Startup] asyncio_winerror_10054_filter=enabled")
    except Exception as exc:
        print(f"[Startup] WARNING: Failed to configure Windows asyncio policy: {exc}")

    try:
        import asyncio.proactor_events as _proactor_events

        if not getattr(_proactor_events._ProactorBasePipeTransport, "_f5_patch_applied", False):
            _orig_call_connection_lost = _proactor_events._ProactorBasePipeTransport._call_connection_lost

            def _patched_call_connection_lost(self, exc):
                try:
                    return _orig_call_connection_lost(self, exc)
                except ConnectionResetError as err:
                    if getattr(err, "winerror", None) == 10054:
                        return
                    raise

            _proactor_events._ProactorBasePipeTransport._call_connection_lost = _patched_call_connection_lost
            _proactor_events._ProactorBasePipeTransport._f5_patch_applied = True
        print("[Startup] asyncio_winerror_10054_proactor_patch=enabled")
    except Exception as exc:
        print(f"[Startup] WARNING: Could not patch Proactor connection reset handling: {exc}")


def print_torch_runtime_info() -> None:
    try:
        import torch
    except Exception as exc:
        print(f"[Startup] WARNING: Could not import torch: {exc}")
        print("[Startup] WARNING: Performance may be very slow. See README section 'Performance / GPU'.")
        return

    cuda_available = bool(torch.cuda.is_available())
    gpu_name = "no-gpu"
    if cuda_available:
        try:
            gpu_name = torch.cuda.get_device_name(0)
        except Exception:
            gpu_name = "cuda-device-unavailable"

    print(f"[Startup] torch={torch.__version__}")
    print(f"[Startup] cuda_available={cuda_available}")
    print(f"[Startup] gpu={gpu_name}")
    if not cuda_available:
        print("[Startup] WARNING: CUDA is disabled. Inference will be slow.")
        print("[Startup] WARNING: See README section 'Performance / GPU'.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run F5 Auto English queue UI.")
    parser.add_argument("--host", default=None, help="Host to bind Gradio server.")
    parser.add_argument("--port", type=int, default=None, help="Port to bind Gradio server.")
    parser.add_argument("--share", action="store_true", help="Enable Gradio share URL.")
    parser.add_argument(
        "--api",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable or disable Gradio API endpoints.",
    )
    return parser.parse_args()


def main() -> None:
    configure_windows_runtime()
    args = parse_args()
    print_torch_runtime_info()

    import gradio as gr
    from app.queue_app import CUSTOM_CSS, create_app
    from f5_tts.infer import utils_infer

    print(f"[Startup] gradio={gr.__version__}")
    asr_mode = "eager" if utils_infer.asr_pipe is not None else "lazy"
    print(f"[Startup] asr_init_mode={asr_mode}")

    app = create_app()
    print("[Startup] gradio_blocks_created=True")

    launch_kwargs = {
        "server_name": args.host,
        "server_port": args.port,
        "share": args.share,
    }
    launch_params = inspect.signature(app.launch).parameters
    if "show_api" in launch_params:
        launch_kwargs["show_api"] = args.api

    css_mode = "none"
    if "css" in launch_params:
        launch_kwargs["css"] = CUSTOM_CSS
        css_mode = "launch"

    print(f"[Startup] gradio_launch=Blocks.launch css_mode={css_mode}")

    queued_app = app.queue(api_open=args.api)
    try:
        queued_app.launch(**launch_kwargs)
    except OSError as exc:
        if launch_kwargs.get("server_port") is not None and "Cannot find empty port" in str(exc):
            print("[Startup] WARNING: Requested port is busy. Retrying with auto-selected port.")
            retry_kwargs = dict(launch_kwargs)
            retry_kwargs["server_port"] = None
            queued_app.launch(**retry_kwargs)
            return
        raise


if __name__ == "__main__":
    main()
