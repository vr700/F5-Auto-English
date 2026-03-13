@echo off
setlocal

cd /d "%~dp0"

set "VENV_DIR=%CD%\.venv"
set "PYTHON_EXE=%VENV_DIR%\Scripts\python.exe"
set "PIP_EXE=%VENV_DIR%\Scripts\pip.exe"

if not exist "%PYTHON_EXE%" (
    echo [1/10] Creating virtual environment at "%VENV_DIR%"...
    py -3.10 -m venv "%VENV_DIR%" 2>nul
    if errorlevel 1 (
        python -m venv "%VENV_DIR%"
        if errorlevel 1 (
            echo Failed to create virtual environment.
            exit /b 1
        )
    )
)

echo [2/10] Upgrading pip/setuptools/wheel...
"%PYTHON_EXE%" -m pip install --upgrade pip setuptools wheel
if errorlevel 1 (
    echo Failed to upgrade pip tools.
    exit /b 1
)

echo [3/10] Running NVIDIA diagnostics...
where nvidia-smi >nul 2>&1
if errorlevel 1 (
    echo WARNING: nvidia-smi not found. NVIDIA driver may be missing or not in PATH.
) else (
    nvidia-smi
)

echo [4/10] Installing local package from ".\app"...
"%PYTHON_EXE%" -m pip install -e ".\app"
if errorlevel 1 (
    echo Primary install failed. Retrying with fallback dependencies...
    "%PYTHON_EXE%" -m pip install -e ".\app" --no-deps
    if errorlevel 1 (
        echo Failed to install local editable package.
        exit /b 1
    )

    "%PYTHON_EXE%" -m pip install ^
      "accelerate>=0.33.0" ^
      "bitsandbytes>0.37.0" ^
      "cached_path" ^
      "click" ^
      "datasets" ^
      "ema_pytorch>=0.5.2" ^
      "gradio>=6.0.0" ^
      "hydra-core>=1.3.0" ^
      "librosa" ^
      "matplotlib" ^
      "numpy<=1.26.4" ^
      "pydantic<=2.10.6" ^
      "pydub" ^
      "pypinyin" ^
      "rjieba" ^
      "safetensors" ^
      "soundfile" ^
      "tomli" ^
      "torchdiffeq" ^
      "tqdm>=4.65.0" ^
      "transformers" ^
      "transformers_stream_generator" ^
      "unidecode" ^
      "vocos" ^
      "wandb" ^
      "x_transformers>=1.31.14"
    if errorlevel 1 (
        echo Failed to install fallback dependencies.
        exit /b 1
    )
)

echo [5/10] Removing torchcodec on Windows (if present)...
"%PYTHON_EXE%" -m pip uninstall -y torchcodec
if errorlevel 1 (
    echo Warning: torchcodec uninstall step returned a non-zero code.
)

echo [6/10] Ensuring audio backend fallback packages...
"%PIP_EXE%" install -U soundfile librosa
if errorlevel 1 (
    echo Failed installing fallback audio packages.
    exit /b 1
)

echo [7/10] Installing CUDA-enabled PyTorch (NVIDIA GPU)...
echo Removing existing torch stack...
"%PIP_EXE%" uninstall -y torch torchvision torchaudio
echo Purging pip cache to avoid CPU wheel reuse...
"%PIP_EXE%" cache purge
echo Trying CUDA 12.1 wheels...
"%PIP_EXE%" install --index-url https://download.pytorch.org/whl/cu121 torch torchvision torchaudio
if not errorlevel 1 goto CUDA_WHEEL_INSTALLED
echo CUDA 12.1 install failed. Falling back to CUDA 11.8 wheels...
"%PIP_EXE%" install --index-url https://download.pytorch.org/whl/cu118 torch torchvision torchaudio
if errorlevel 1 (
    echo Failed to install CUDA-enabled torch stack (cu121 and cu118 both failed).
    exit /b 1
)
:CUDA_WHEEL_INSTALLED

echo [7.5/10] Ensuring torchcodec remains removed after installs...
"%PYTHON_EXE%" -m pip uninstall -y torchcodec

echo [8/10] Validating CUDA availability...
"%PYTHON_EXE%" -c "import torch; print('torch', torch.__version__); print('cuda_available', torch.cuda.is_available()); print('cuda_version', torch.version.cuda); print('device_count', torch.cuda.device_count()); print('gpu', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'no-gpu')"
if errorlevel 1 (
    echo CUDA validation command failed.
    exit /b 1
)
"%PYTHON_EXE%" -c "import torch, sys; ok=torch.cuda.is_available(); print('CUDA_OK', ok); sys.exit(0 if ok else 1)"
if errorlevel 1 echo WARNING: CUDA is not available. Check nvidia-smi, NVIDIA drivers, and re-run install.bat.

echo [9/10] Verifying torch + transformers import...
"%PYTHON_EXE%" -c "import torch; import transformers; print('ok')"
if errorlevel 1 (
    echo Torch/Transformers verification failed.
    exit /b 1
)

echo [10/10] Verifying f5_tts import...
"%PYTHON_EXE%" -c "from f5_tts.infer.infer_gradio import infer; print('infer ok')"
if errorlevel 1 (
    echo Import verification failed.
    exit /b 1
)

echo Installation completed successfully.
echo Next step: run.bat
exit /b 0
