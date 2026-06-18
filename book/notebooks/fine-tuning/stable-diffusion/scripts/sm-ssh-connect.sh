#!/bin/bash

# 아래는 SSM Agent 설치 스크립트입니다.
# 리전 자동 감지
REGION_NAME=$(curl -s http://169.254.169.254/latest/meta-data/placement/availability-zone | sed -e 's/.$//')

# Amazon Linux 2 기준 (x86_64)
sudo yum install -y https://s3.${REGION_NAME}.amazonaws.com/amazon-ssm-${REGION_NAME}/latest/linux_amd64/amazon-ssm-agent.rpm

sudo systemctl enable amazon-ssm-agent
sudo systemctl start amazon-ssm-agent

# sagemaker-ssh-helper가 설치되어 있어야 함.
pip install sagemaker-ssh-helper

#sm-ssh connect sagemakernotebookinstance-9uzm.notebook.us-west-2.sagemaker.aws
sm-ssh connect sagemakernotebookinstance-9uzm.notebook.sagemaker
