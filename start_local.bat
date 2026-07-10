@echo off
SETLOCAL EnableDelayedExpansion

echo ===================================================
echo   Nosana VLM Local Container Startup (Docker/Podman)
echo ===================================================
echo.

:: 1. Attempt Docker Compose
where docker >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    echo [INFO] Docker detected. Attempting to start container via docker compose...
    docker compose up -d
    if %ERRORLEVEL% EQU 0 (
        echo.
        echo [SUCCESS] VLM is running locally via Docker!
        echo [INFO] Endpoint: http://localhost:11434
        echo [INFO] Model: llava
        exit /b 0
    ) else (
        echo [WARNING] Docker compose failed. Trying Podman...
        echo.
    )
) else (
    echo [INFO] Docker not found. Checking for Podman...
)

:: 2. Attempt Podman (Compose or Native CLI)
where podman >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    echo [INFO] Podman detected. Checking for podman-compose...
    where podman-compose >nul 2>nul
    if %ERRORLEVEL% EQU 0 (
        echo [INFO] Starting container via podman-compose...
        podman-compose up -d
        if %ERRORLEVEL% EQU 0 (
            echo.
            echo [SUCCESS] VLM is running locally via Podman Compose!
            echo [INFO] Endpoint: http://localhost:11434
            echo [INFO] Model: llava
            exit /b 0
        )
    )
    
    echo [INFO] podman-compose not available or failed. Running via Podman CLI directly...
    
    :: Create volume if not exists
    podman volume create ollama_storage >nul 2>nul
    
    :: Attempt Podman with GPU support
    echo [INFO] Trying to start container with NVIDIA GPU acceleration...
    podman run -d --name nosana-vlm-local -p 11434:11434 --device nvidia.com/gpu=all -v ollama_storage:/root/.ollama docker.io/ollama/ollama:latest /bin/sh -c "ollama serve & sleep 5 && ollama pull llava && wait"
    if %ERRORLEVEL% EQU 0 (
        echo.
        echo [SUCCESS] VLM is running locally via Podman (GPU accelerated)!
        echo [INFO] Endpoint: http://localhost:11434
        echo [INFO] Model: llava
        exit /b 0
    ) else (
        echo [WARNING] Podman GPU start failed (could be due to missing nvidia container tools).
        echo [INFO] Retrying Podman in CPU-only mode...
        
        podman rm -f nosana-vlm-local >nul 2>nul
        podman run -d --name nosana-vlm-local -p 11434:11434 -v ollama_storage:/root/.ollama docker.io/ollama/ollama:latest /bin/sh -c "ollama serve & sleep 5 && ollama pull llava && wait"
        if %ERRORLEVEL% EQU 0 (
            echo.
            echo [SUCCESS] VLM is running locally via Podman (CPU-only)!
            echo [INFO] Endpoint: http://localhost:11434
            echo [INFO] Model: llava
            exit /b 0
        )
    )
)

echo.
echo [ERROR] Neither Docker nor Podman could be started successfully.
echo Please ensure Docker Desktop or Podman Desktop is installed and running.
echo.
exit /b 1
