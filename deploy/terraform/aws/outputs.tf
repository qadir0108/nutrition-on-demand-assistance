output "cluster_name" { value = module.eks.cluster_name }
output "ecr_repository_url" { value = aws_ecr_repository.app.repository_url }
output "db_endpoint" { value = module.db.db_instance_endpoint }
output "redis_endpoint" { value = aws_elasticache_replication_group.redis.primary_endpoint_address }
output "exports_bucket" { value = aws_s3_bucket.exports.id }
output "waf_acl_arn" { value = aws_wafv2_web_acl.alb.arn }
output "app_secret_name" { value = aws_secretsmanager_secret.app.name }
