#!/bin/bash

pip freeze > .requirements.txt
pip uninstall -r .requirements.txt -y
rm -rf .requirements.txt
