#!/bin/bash

# braço B
for m in deepseek-v4-pro glm-5.1 kimi-k3; do
  .venv/bin/python -m src.pipeline.run_experiment --model "$m-repairthink" --feedback static --tasks subset --samples 3 --gen-source feedback-static-r0-t1.0-p1.0 --gen-source-model "$m" --gen-source-reports
done
# braço C
for m in deepseek-v4-pro glm-5.1 kimi-k3; do
  .venv/bin/python -m src.pipeline.run_experiment --model "$m" --feedback static+history --tasks subset --samples 3 --gen-source feedback-static-r0-t1.0-p1.0 --gen-source-reports
done