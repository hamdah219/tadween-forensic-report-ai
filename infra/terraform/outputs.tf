output "frontend_network_name" {
  description = "Docker frontend network name."
  value       = docker_network.frontend.name
}

output "backend_network_name" {
  description = "Docker backend network name."
  value       = docker_network.backend.name
}

output "host_access_network_name" {
  description = "Docker host_access network name."
  value       = docker_network.host_access.name
}

output "postgres_data_volume_name" {
  description = "postgres_data volume name."
  value       = docker_volume.postgres_data.name
}

output "pdf_exports_volume_name" {
  description = "pdf_exports volume name."
  value       = docker_volume.pdf_exports.name
}

output "mlflow_artifacts_volume_name" {
  description = "mlflow_artifacts volume name."
  value       = docker_volume.mlflow_artifacts.name
}

output "redis_data_volume_name" {
  description = "redis_data volume name."
  value       = docker_volume.redis_data.name
}

output "prometheus_data_volume_name" {
  description = "prometheus_data volume name."
  value       = docker_volume.prometheus_data.name
}

output "grafana_data_volume_name" {
  description = "grafana_data volume name."
  value       = docker_volume.grafana_data.name
}
