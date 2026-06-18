#!/bin/bash

set -e

terragrunt run-all apply --queue-include-dir environments/prod --auto-approve --non-interactive
