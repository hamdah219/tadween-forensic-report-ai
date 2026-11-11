resource "docker_network" "frontend" {
  name   = "${var.project_name}_frontend"
  driver = "bridge"
}

resource "docker_network" "backend" {
  name     = "${var.project_name}_backend"
  driver   = "bridge"
  internal = true
}

resource "docker_network" "host_access" {
  name   = "${var.project_name}_host_access"
  driver = "bridge"
}

resource "docker_volume" "postgres_data" {
  name = "${var.project_name}_postgres_data"

  lifecycle {
    prevent_destroy = true
  }
}

resource "docker_volume" "pdf_exports" {
  name = "${var.project_name}_pdf_exports"

  lifecycle {
    prevent_destroy = true
  }
}

resource "docker_volume" "mlflow_artifacts" {
  name = "${var.project_name}_mlflow_artifacts"

  lifecycle {
    prevent_destroy = true
  }
}

resource "docker_volume" "redis_data" {
  name = "${var.project_name}_redis_data"
}

resource "docker_volume" "prometheus_data" {
  name = "${var.project_name}_prometheus_data"
}

resource "docker_volume" "grafana_data" {
  name = "${var.project_name}_grafana_data"
}
