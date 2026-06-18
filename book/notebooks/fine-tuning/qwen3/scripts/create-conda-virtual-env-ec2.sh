#!/bin/bash
set -e  # 에러 발생 시 즉시 종료

# ~/.local/bin을 PATH에 추가 (pip 스크립트 경고 방지)
export PATH="$HOME/.local/bin:$PATH"

#####################################
# Access the provided argument
#####################################
# If the first argument is not provided, use "qwen3-py312" as default
env_name=${1:-"qwen3-py312"}
echo "========================================" >&2
echo "[Step 1/7] Starting conda environment setup" >&2
echo "Environment name: $env_name" >&2
echo "========================================" >&2

export VirtualEnv=$env_name

#####################################
# Conda TOS 수락 (non-interactive 환경에서 필요)
#####################################
conda tos accept --override-channels --channel https://repo.anaconda.com/pkgs/main 2>/dev/null || true
conda tos accept --override-channels --channel https://repo.anaconda.com/pkgs/r 2>/dev/null || true

#####################################
# Create conda virtual env.
#####################################
echo "[Step 2/7] Creating conda environment with Python 3.12.12..." >&2
conda create -y -n $VirtualEnv python=3.12.12 pip ipykernel jupyter notebook zeromq pyzmq
echo "✓ Conda environment created" >&2

# Wait for conda env creation to stabilize
echo "Waiting 10 seconds for conda environment to stabilize..." >&2
sleep 10

#####################################
# Activate the given $VirtualEnv
#####################################
echo "[Step 3/7] Activating conda environment..." >&2
# non-interactive 쉘에서는 ~/.bashrc가 conda init을 실행하지 않을 수 있으므로 직접 source
CONDA_BASE=$(conda info --base 2>/dev/null || echo "$HOME/miniconda3")
source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate $VirtualEnv

# show current virtual env.
echo "Current virtual environments:" >&2
conda info --envs >&2
echo "Active Python: $(which python)" >&2
echo "Python version: $(python --version)" >&2

#####################################
# Install Python package and register ipykernel to show Kernel in Jupyter Notebook.
#####################################
echo "[Step 4/7] Registering Jupyter kernel..." >&2
rm -rf ~/.cache/pip/*
pip install --upgrade pip
python -m ipykernel install --user --name=$VirtualEnv --display-name "Python ($VirtualEnv)"
echo "✓ Jupyter kernel registered" >&2

#####################################
# 추가 라이브러리 설치
#####################################
echo "[Step 5/7] Installing additional libraries..." >&2

# 리포지토리 루트 탐지 (SageMaker: ~/SageMaker/ax-on-mastery, EC2: ~/ax-on-mastery)
if [ -d "$HOME/SageMaker/ax-on-mastery" ]; then
  cd "$HOME/SageMaker/ax-on-mastery"
elif [ -d "$HOME/ax-on-mastery" ]; then
  cd "$HOME/ax-on-mastery"
else
  echo "WARNING: ax-on-mastery 디렉토리를 찾을 수 없습니다. 현재 디렉토리에서 계속합니다." >&2
fi

# NumPy만 Conda를 통해 Pre-built된 라이브러리 설치
echo "  - Installing NumPy via conda (pre-built binary)..." >&2
conda install -y numpy

# Python Dotenv 라이브러리를 설치합니다.
echo "  - Installing python-dotenv and jupyter-black..." >&2
pip install -qU python-dotenv==1.0.0 jupyter-black

# 로깅 등을 위해 AWS Lambda Powertools 설치합니다.
echo "  - Installing aws-lambda-powertools and termcolor..." >&2
pip install -qU aws-lambda-powertools==3.11.0 termcolor

# 마지막으로 빌드 인스턴스에서 빌드 과정 중 필요한 라이브러리를 설치합니다.
echo "  - Installing requirements for fine-tuning topics in Jupyter notebook..." >&2
pip install -r book/notebooks/fine-tuning/qwen3/notebook/requirements.txt

# 백엔드 소스가 사용하는 의존성을 설치합니다.
echo "  - Installing common layer requirements..." >&2
pip install -r src/lambda/layers/common/requirements.txt

# tqdm 라이브러리 호환을 위한 설치
echo "  - Upgrading tqdm and ipywidgets..." >&2
pip install --upgrade tqdm ipywidgets

echo "✓ All libraries installed" >&2

#####################################
# 최종 확인 및 안내
#####################################
echo "[Step 6/7] Verifying installation..." >&2
echo "Available Jupyter kernels:" >&2
jupyter kernelspec list >&2

echo "[Step 7/7] Refreshing Jupyter kernel list (no server restart needed)..." >&2
# Jupyter의 EnvironmentKernelSpecManager가 3분 주기로 자동 탐지하므로
# 서버 재시작 불필요. 재시작 시 기존 presigned URL이 무효화됨.
jupyter kernelspec list > /dev/null 2>&1 || true

# # 🚨 (2026-05-25) 커널 재시작으로 원복
# echo "[Step 7/7] Restarting Jupyter server..." >&2
# sudo systemctl restart jupyter-server || echo "Warning: Failed to restart jupyter-server (may not be critical)" >&2

#####################################
## Show usage command
#####################################
echo "========================================" >&2
echo "✓ Setup completed successfully!" >&2
echo "========================================" >&2
echo "# To show conda env, use:" >&2
echo "#   conda env list" >&2
echo "# To activate this environment, use:" >&2
echo "#   conda activate $VirtualEnv" >&2
echo "# To deactivate an active environment, use:" >&2
echo "#   conda deactivate" >&2
echo "# To remove this environment, use:" >&2
echo "#   conda env remove -n $VirtualEnv" >&2
echo "# To show jupyter kernels:" >&2
echo "#   jupyter kernelspec list" >&2
echo "# To remove this jupyter kernel:" >&2
echo "#   jupyter kernelspec uninstall -y $VirtualEnv" >&2
echo "========================================" >&2
