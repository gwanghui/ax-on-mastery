#!/bin/bash

# Docker Installation Script for Ubuntu
# This script installs Docker CE on Ubuntu systems

set -e

echo "INFO: Starting Docker installation"

# Update package index
echo "INFO: Updating package index"
sudo apt-get update

# Install prerequisites
echo "INFO: Installing prerequisites"
sudo apt-get install -y \
    ca-certificates \
    curl \
    gnupg \
    lsb-release

# Add Docker's official GPG key
echo "INFO: Adding Docker GPG key"
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

# Set up the Docker repository
echo "INFO: Adding Docker repository"
echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
  $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

# Update package index again
echo "INFO: Updating package index with Docker repository"
sudo apt-get update

# Install Docker Engine, CLI, and plugins
echo "INFO: Installing Docker packages"
sudo apt-get install -y \
    docker-ce \
    docker-ce-cli \
    containerd.io \
    docker-buildx-plugin \
    docker-compose-plugin

# Add current user to docker group
echo "INFO: Adding current user ($USER) to docker group"
sudo usermod -aG docker $USER

# Enable and start Docker service
echo "INFO: Enabling and starting Docker service"
sudo systemctl enable docker
sudo systemctl start docker

# Verify installation
echo "INFO: Verifying Docker installation"
sudo docker --version
sudo docker compose version

echo ""
echo "SUCCESS: Docker installation completed!"
echo ""
echo "IMPORTANT: You need to log out and log back in for group changes to take effect."
echo "Alternatively, run: newgrp docker"
echo ""
echo "To verify Docker is working, run: docker run hello-world"
