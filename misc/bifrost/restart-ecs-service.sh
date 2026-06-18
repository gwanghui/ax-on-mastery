#!/bin/bash

aws ecs update-service --cluster bifrost-cluster --service bifrost-service --desired-count 1 --force-new-deployment --region ap-northeast-2