#!/bin/bash

# 테이블 삭제
aws dynamodb delete-table --table-name corporation --output text
