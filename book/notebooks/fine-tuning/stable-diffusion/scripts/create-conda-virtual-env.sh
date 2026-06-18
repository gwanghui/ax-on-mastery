#!/bin/bash

#####################################
# Access the provided argument
#####################################
# If the first argument is not provided, use "sdxl-py311" as default
env_name=${1:-"sdxl-py311"}
echo "The conda virtual environment name is: $env_name"

export VirtualEnv=$env_name

#####################################
# Create conda virtual env.
#####################################
conda create -y -n $VirtualEnv python=3.12.12 ipykernel jupyter notebook zeromq pyzmq

# Wait for 5 seconds
echo "# Wait for 10 seconds to proceed with next step"
sleep 10

#####################################
# Activate the given $VirtualEnv
#####################################
source ~/.bashrc
conda activate $VirtualEnv

# show current virtual env.
echo "# Current virtual environments..."
conda info --envs
which python
echo ""

# wait for  seconds
echo "## Wait for seconds to proceed with next step"
sleep 5

#####################################
# Install Python package and register ipykernel to show Kernel in Jupyter Notebook.
#####################################

rm -rf ~/.cache/pip/*
pip install --upgrade pip
python -m ipykernel install --user --name=$VirtualEnv --display-name "Python ($VirtualEnv)"

# wait for  seconds
echo "## Wait for seconds to proceed with next step"
sleep 5

#####################################
## Show usage command
#####################################
echo "# To show conda env, use"
echo "#"
echo "# conda env list"
echo "# To activate this environment, use"
echo "#"
echo "# conda activate" $VirtualEnv
echo "#"
echo "# To deactivate an active environment, use"
echo "#"
echo "# $ conda deactivate"
echo "#"
echo "# To remove an active environment, use"
echo "# conda env remove -n" $VirtualEnv
echo "# Show jupyter kernels"
echo "# jupyter kernelspec list"
echo "# Remove the given jupyter kernels"
echo "# jupyter kernelspec uninstall -y " $VirtualEnv
echo ""

# Apply this setting
source ~/.bashrc
