#!/bin/bash

SG_ID="sg-0253972ba5d3c1388"

# 현재 호스트의 Public IP 조회
MY_IP=$(curl -s ifconfig.me || curl -s api.ipify.org)
if [ -z "$MY_IP" ]; then
  echo "Failed to get public IP"
  exit 1
fi

# 현재 호스트명
DESCRIPTION=$(hostname)

echo "Adding ${MY_IP}/32 to security group ${SG_ID} (description: ${DESCRIPTION})"

aws ec2 authorize-security-group-ingress \
  --group-id "$SG_ID" \
  --ip-permissions "IpProtocol=tcp,FromPort=80,ToPort=80,IpRanges=[{CidrIp=${MY_IP}/32,Description=${DESCRIPTION}}]" \
  2>&1

if [ $? -eq 0 ]; then
  echo "Successfully added ingress rule."
else
  echo "Failed or rule already exists."
fi
