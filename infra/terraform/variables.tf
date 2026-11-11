variable "project_name" {
  type        = string
  description = "Prefix for Docker network and volume names."
  default     = "tadween"
}

variable "docker_host" {
  type        = string
  nullable    = true
  description = "Docker API endpoint. Override with TF_VAR_docker_host on Linux hosts."
  default     = null
}
