# 환경 설정

## AWS 환경 설정

1. AWS Builder ID 로그인 
    1. https://profile.aws.amazon.com/ 
2. AWS Code Catalyst 설정
3. 

## VSCode & Python 환경 설정

1. 현재 Linux의 버전 확인
    
    ```bash
    cat /etc/os-release
    ```
    
2. Python version 확인
    
    ```bash
    python --version 
    ```
    
3. 먼저 시스템 패키지를 업데이트합니다:
    
    ```bash
    sudo yum update -y
    sudo yum install -y gcc zlib-devel bzip2 bzip2-devel patch readline-devel sqlite sqlite-devel openssl-devel tk-devel libffi-devel
    
    ```
    
4. pyenv 설치
    
    ```bash
    curl -fsSL https://pyenv.run | bash
    
    # 변경사항 bash 적용
    source ~/.configure_bash.sh 
    ```
    
5. python 3.12 설치
    
    ```bash
    pyenv install 3.12.12
    pyenv global 3.12.12
    ```
    
6. pyenv 사용 팁 : 잘 활용하지는 않을 것으로 예상
    
    ```bash
    # 특정 디렉토리에 python 버전 설정
    pyenv local 3.12.12
    
    # 사용 가능한 Python 버전 목록 확인
    pyenv versions
    
    # 설치 가능한 Python 버전 목록 확인
    pyenv install --list
    
    # 가상 환경 생성
    pyenv virtualenv 3.12.12 venv
    
    # 가상 환경 활성화
    pyenv activate myproject
    
    # 가상 환경 비활성화
    pyenv deactivate
    ```
    
7. Python3-pip 패키지를 설치합니다:
    
    ```bash
    sudo yum install -y python3-pip
    sudo yum install -y git
    ```
    
8. 설치가 완료되면  버전을 확인하여 제대로 설치되었는지 확인합니다:
    
    ```bash
    pip3 --version
    git --version
    pyenv --version
    ```
    

## Jupyter notebook 설치

Amazon Linux 2023에서 Jupyter Notebook을 설치하는 방법을 단계별로 설명해드리겠습니다:

1. 가상 환경 사용을 설정하고, Jupyter를 설치
    
    ```
    python3 -m venv venv
    source venv/bin/activate
    pip install jupyter ipykernel
    ```
    
2. Jupyter Notebook 실행:
    
    ```
    jupyter notebook
    
    # jupyter notebook 실행 확인 후 ctrl + c 로 종료
    ```
    
3. VSCode 우측에서 Kernel 선택
