# terraform and provider versions
terraform {
  required_version = ">= 1.5"
  required_providers {
    aws    = { source = "hashicorp/aws", version = "~> 6.0" }
    random = { source = "hashicorp/random", version = "~> 3.6" }
  }
}

# resources are created in Sydney (ap-southeast-2); the tag identifies them in the bill
provider "aws" {
  region = "ap-southeast-2"
  default_tags {
    tags = { Project = "flashpulse" }
  }
}

# my public IP like 203.0.113.7/32, set in terraform.tfvars (not pushed to git)
variable "my_ip_cidr" {
  type = string
}

# public github repo url (ends in .git), the EC2 clones it on startup
variable "repo_url" {
  type = string
}

# set true only when I want a second instance to run k6 from inside the VPC
variable "loadgen" {
  type    = bool
  default = false
}

# random token for the app's admin endpoints, so no secret sits in the code
resource "random_password" "admin" {
  length  = 20
  special = false
}
