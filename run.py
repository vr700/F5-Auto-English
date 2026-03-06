from __future__ import annotations

import argparse
import inspect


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
    args = parse_args()
    print_torch_runtime_info()
    import gradio as gr              
    from app.queue_app import create_app              

    print(f"[Startup] gradio={gr.__version__}")
    app = create_app()
    launch_kwargs = {
        "server_name": args.host,
        "server_port": args.port,
        "share": args.share,
    }
    launch_params = inspect.signature(app.launch).parameters
    if "show_api" in launch_params:
        launch_kwargs["show_api"] = args.api

    app.queue(api_open=args.api).launch(**launch_kwargs)


if __name__ == "__main__":
    main()
