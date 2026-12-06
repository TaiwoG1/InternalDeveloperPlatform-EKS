output "state_bucket" {
  value = aws_s3_bucket.state.bucket
}

output "ci_role_arn" {
  value = aws_iam_role.ci.arn
}

output "ecr_registry" {
  value = "${data.aws_caller_identity.current.account_id}.dkr.ecr.${var.region}.amazonaws.com"
}
