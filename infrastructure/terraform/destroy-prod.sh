#!/bin/bash

set -e

terragrunt run-all destroy --queue-include-dir environments/prod --auto-approve --non-interactive

