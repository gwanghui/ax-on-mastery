#!/bin/bash

grep -L -r -e "boto3" -e "sagemaker" book/notebooks/*.ipynb
