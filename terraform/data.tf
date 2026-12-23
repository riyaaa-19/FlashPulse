# RDS needs a subnet group; it uses the two private subnets
resource "aws_db_subnet_group" "db" {
  name       = "flashpulse-db"
  subnet_ids = aws_subnet.private[*].id
}

# MySQL database: single AZ and no backups to keep the cost low
# RDS creates the admin password and stores it in Secrets Manager
resource "aws_db_instance" "mysql" {
  identifier                  = "flashpulse-db"
  engine                      = "mysql"
  engine_version              = "8.0"
  instance_class              = "db.t4g.micro"
  allocated_storage           = 20
  db_name                     = "flashpulse"
  username                    = "admin"
  manage_master_user_password = true
  db_subnet_group_name        = aws_db_subnet_group.db.name
  vpc_security_group_ids      = [aws_security_group.db.id]
  publicly_accessible         = false
  multi_az                    = false
  backup_retention_period     = 0
  skip_final_snapshot         = true
  apply_immediately           = true
}

# cache subnet group, same private subnets
resource "aws_elasticache_subnet_group" "cache" {
  name       = "flashpulse-cache"
  subnet_ids = aws_subnet.private[*].id
}

# single-node Redis cache
resource "aws_elasticache_cluster" "redis" {
  cluster_id           = "flashpulse-cache"
  engine               = "redis"
  engine_version       = "7.1"
  node_type            = "cache.t3.micro"
  num_cache_nodes      = 1
  parameter_group_name = "default.redis7"
  subnet_group_name    = aws_elasticache_subnet_group.cache.name
  security_group_ids   = [aws_security_group.cache.id]
}
