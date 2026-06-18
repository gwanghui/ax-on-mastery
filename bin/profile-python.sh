#!/bin/bash

# 아래는 예시 파이썬 파일
python -m cProfile -o profile_output.prof src/lambda/guardrails/functions/index.py

# 저장된 프로파일 파일 분석
python -c "
import pstats
p = pstats.Stats('profile_output.prof')
p.sort_stats('cumulative').print_stats(20)
"
