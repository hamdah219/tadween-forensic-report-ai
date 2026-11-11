terraform {
  required_version = ">= 1.5.0"

  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "4.6.0"
    }
  }
}

provider "docker" {
  # Prototype default: Docker Desktop on macOS.
  # Override with TF_VAR_docker_host=unix:///var/run/docker.sock on Linux.
  host = coalesce(var.docker_host, "unix://${pathexpand("~/.docker/run/docker.sock")}")
}
