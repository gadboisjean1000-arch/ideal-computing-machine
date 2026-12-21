terraform {
  required_version = ">= 1.6.0"

  required_providers {
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.13"
    }
  }
}

variable "trust_domain" {
  type        = string
  description = "Domaine de confiance SPIFFE / Smallstep pour Supela-K3-Omega"
  default     = "supela.local"
}

variable "k8s_service_host" {
  type        = string
  description = "Adresse de l'API Kubernetes cible pour Cilium sans kube-proxy"
  default     = "127.0.0.1"
}

variable "k8s_service_port" {
  type        = number
  description = "Port de l'API Kubernetes cible"
  default     = 6443
}

resource "helm_release" "cilium" {
  name       = "cilium"
  repository = "https://helm.cilium.io/"
  chart      = "cilium"
  namespace  = "kube-system"

  set {
    name  = "operator.replicas"
    value = "1"
  }
  set {
    name  = "hubble.enabled"
    value = "true"
  }
  set {
    name  = "hubble.relay.enabled"
    value = "true"
  }
  set {
    name  = "hubble.ui.enabled"
    value = "true"
  }
  set {
    name  = "k8sServiceHost"
    value = var.k8s_service_host
  }
  set {
    name  = "k8sServicePort"
    value = tostring(var.k8s_service_port)
  }
}

resource "helm_release" "step_ca" {
  name             = "step-ca"
  repository       = "https://smallstep.github.io/helm-charts/"
  chart            = "step-certificates"
  namespace        = "step-system"
  create_namespace = true
}

resource "helm_release" "spire" {
  name             = "spire"
  repository       = "https://spiffe.github.io/helm-charts-hardened/"
  chart            = "spire"
  namespace        = "spire-system"
  create_namespace = true

  set {
    name  = "global.spire.trustDomain"
    value = var.trust_domain
  }
}
