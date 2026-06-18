resource "aws_s3_bucket" "website_logs" {
  bucket        = "website-logs-${data.aws_caller_identity.current.account_id}"
  force_destroy = !var.retain_on_delete
}

resource "aws_s3_bucket_versioning" "website_logs" {
  bucket = aws_s3_bucket.website_logs.id
  versioning_configuration {
    status = "Enabled"
  }
}

# 로그 버킷 설정
resource "aws_s3_bucket_public_access_block" "website_logs" {
  bucket = aws_s3_bucket.website_logs.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "website_logs" {
  bucket = aws_s3_bucket.website_logs.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# SSL 적용을 위한 버킷 정책
resource "aws_s3_bucket_policy" "website_logs_secure_transport_policy" {
  bucket = aws_s3_bucket.website_logs.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "EnforceSSLOnly"
        Effect    = "Deny"
        Principal = "*"
        Action    = "s3:*"
        Resource = [
          aws_s3_bucket.website_logs.arn,
          "${aws_s3_bucket.website_logs.arn}/*"
        ]
        Condition = {
          Bool = {
            "aws:SecureTransport" : "false"
          }
        }
      }
    ]
  })
}


# 웹사이트 버킷 생성
resource "aws_s3_bucket" "website" {
  bucket        = "website-${data.aws_caller_identity.current.account_id}"
  force_destroy = !var.retain_on_delete
}

resource "aws_s3_bucket_logging" "website" {
  bucket = aws_s3_bucket.website.id

  target_bucket = aws_s3_bucket.website_logs.id
  target_prefix = "logs/"
}

# 웹사이트 버킷 설정
resource "aws_s3_bucket_public_access_block" "website_bucket_public_access_block" {
  bucket = aws_s3_bucket.website.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "website_bucket_encryption" {
  bucket = aws_s3_bucket.website.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# SSL 적용을 위한 버킷 정책
resource "aws_s3_bucket_policy" "website_secure_transport_policy" {
  bucket = aws_s3_bucket.website.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "EnforceSSLOnly"
        Effect    = "Deny"
        Principal = "*"
        Action    = "s3:*"
        Resource = [
          aws_s3_bucket.website.arn,
          "${aws_s3_bucket.website.arn}/*"
        ]
        Condition = {
          Bool = {
            "aws:SecureTransport" : "false"
          }
        }
      }
    ]
  })
}

/////////////////////////////////////
///// CLOUDFRONT IMPLEMENTATION /////
/////////////////////////////////////

# Origin Access Identity 생성
resource "aws_cloudfront_origin_access_identity" "s3_oai" {
  comment = "S3OAI"
}

# S3 버킷 정책 생성
resource "aws_s3_bucket_policy" "website_bucket_policy" {
  bucket = aws_s3_bucket.website.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "AllowCloudFrontOAIRead"
        Effect = "Allow"
        Principal = {
          AWS = aws_cloudfront_origin_access_identity.s3_oai.iam_arn
        }
        Action = [
          "s3:GetBucket*",
          "s3:GetObject*",
          "s3:List*"
        ]
        Resource = [
          aws_s3_bucket.website.arn,
          "${aws_s3_bucket.website.arn}/*"
        ]
      }
    ]
  })
}

# S3 버킷 생성
resource "aws_s3_bucket" "distribution_logs" {
  bucket        = "distribution-logs-${data.aws_caller_identity.current.account_id}"
  force_destroy = !var.retain_on_delete
}

resource "aws_s3_bucket_versioning" "distribution_logs" {
  bucket = aws_s3_bucket.distribution_logs.id
  versioning_configuration {
    status = "Enabled"
  }
}

# 객체 소유권 설정
resource "aws_s3_bucket_ownership_controls" "distribution_logs" {
  bucket = aws_s3_bucket.distribution_logs.id

  rule {
    object_ownership = "ObjectWriter"
  }
}

# 퍼블릭 액세스 차단
resource "aws_s3_bucket_public_access_block" "distribution_logs" {
  bucket = aws_s3_bucket.distribution_logs.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# 서버 사이드 암호화 설정
resource "aws_s3_bucket_server_side_encryption_configuration" "distribution_logs" {
  bucket = aws_s3_bucket.distribution_logs.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# SSL 강제 적용을 위한 버킷 정책
resource "aws_s3_bucket_policy" "distribution_logs" {
  bucket = aws_s3_bucket.distribution_logs.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "EnforceSSLOnly"
        Effect    = "Deny"
        Principal = "*"
        Action    = "s3:*"
        Resource = [
          aws_s3_bucket.distribution_logs.arn,
          "${aws_s3_bucket.distribution_logs.arn}/*"
        ]
        Condition = {
          Bool = {
            "aws:SecureTransport" : "false"
          }
        }
      }
    ]
  })
}

locals {
  # 기본 URL 배열 생성
  base_file_bucket_urls = [
    "https://${var.chatbot_files_bucket_name}.s3-accelerate.amazonaws.com",
    "https://${var.chatbot_files_bucket_name}.s3.amazonaws.com"
  ]

  # uploadBucket이 존재할 경우 추가할 URL 배열
  # upload_bucket_urls = [
  #   "https://${aws_s3_bucket.upload_bucket.bucket}.s3-accelerate.amazonaws.com",
  #   "https://${aws_s3_bucket.upload_bucket.bucket}.s3.amazonaws.com"
  # ]

  # 두 배열 결합
  # file_bucket_urls = concat(local.base_file_bucket_urls, local.upload_bucket_urls)
  file_bucket_urls = concat(local.base_file_bucket_urls)
}

# Response Headers Policy 생성
variable "websocket_url" {
  default = ""
}
variable "graphql_url" {
  default = ""
}
resource "aws_cloudfront_response_headers_policy" "response_headers_policy" {
  name    = "ResponseHeadersPolicy"
  comment = "Response header policy for the website distribution"

  security_headers_config {
    content_security_policy {
      content_security_policy = join("", [
        "default-src 'self';",
        "connect-src 'self' https://cognito-idp.${data.aws_region.current.name}.amazonaws.com/ ",
        "${var.websocket_url} ${join(" ", local.file_bucket_urls)} ${var.graphql_url};",
        "font-src 'self' data:;",
        "img-src 'self' ${join(" ", local.file_bucket_urls)} blob:;",
        "media-src 'self' ${join(" ", local.file_bucket_urls)} blob:;",
        "style-src 'self' 'unsafe-inline';"
      ])
      override = true
    }

    content_type_options {
      override = true
    }

    frame_options {
      frame_option = "DENY"
      override     = true
    }

    referrer_policy {
      referrer_policy = "no-referrer"
      override        = true
    }

    strict_transport_security {
      access_control_max_age_sec = 47304000
      include_subdomains         = true
      override                   = true
    }

    xss_protection {
      protection = true
      mode_block = false
      override   = true
    }
  }
}

# CloudFront Distribution 생성
resource "aws_cloudfront_distribution" "website" {
  default_root_object = "index.html"
  enabled             = true
  http_version        = "http2"

  # O2025-03-11) KSH: CloudFront의 가격 클래스를 "PriceClass_200"로 설정 (아시아 포함)
  # price_class        = "PriceClass_All"
  price_class = "PriceClass_200"

  # Origin 설정
  origin {
    domain_name = aws_s3_bucket.website.bucket_regional_domain_name
    origin_id   = "S3-${aws_s3_bucket.website.id}"

    s3_origin_config {
      origin_access_identity = aws_cloudfront_origin_access_identity.s3_oai.cloudfront_access_identity_path
    }
  }

  # 기본 캐시 동작
  default_cache_behavior {
    allowed_methods = ["GET", "HEAD", "OPTIONS"]
    cached_methods = ["GET", "HEAD", "OPTIONS"]
    target_origin_id = "S3-${aws_s3_bucket.website.id}"

    viewer_protocol_policy = "redirect-to-https"
    compress               = true

    cache_policy_id            = data.aws_cloudfront_cache_policy.caching_optimized.id
    response_headers_policy_id = aws_cloudfront_response_headers_policy.response_headers_policy.id
  }

  # # React Router를 위한 에러 페이지 설정 추가
  custom_error_response {
    error_code         = 404
    response_code      = 200
    response_page_path = "/index.html"
    error_caching_min_ttl = 0
  }

  # 로깅 설정
  logging_config {
    include_cookies = false
    bucket          = aws_s3_bucket.distribution_logs.bucket_domain_name
  }

  # 지역 제한 설정
  restrictions {
    geo_restriction {
      restriction_type = "none"  # 제한 없음
      # locations = []      # 빈 locations 리스트
    }
  }

  # 뷰어 인증서 설정
  viewer_certificate {
    cloudfront_default_certificate = true
  }
}

# 캐싱 최적화 정책 데이터 소스
data "aws_cloudfront_cache_policy" "caching_optimized" {
  name = "Managed-CachingOptimized"
}

locals {
  sagemaker_embedding_models = [
    for model in var.embeddings_models : model
    if model.provider == "sagemaker"
  ]
}

# 프론트엔드 익스포트 파일 정의
resource "local_file" "aws_exports" {
  filename = "${path.module}/aws-exports.json"
  content = jsonencode({
    aws_project_region           = data.aws_region.current.name
    # Just use the current region.
    aws_cognito_region           = data.aws_region.current.name
    aws_user_pools_id            = var.cognito_user_pool_id
    aws_user_pools_web_client_id = var.cognito_user_pool_client_id

    Auth = {
      region              = data.aws_region.current.name
      userPoolId          = var.cognito_user_pool_id
      userPoolWebClientId = var.cognito_user_pool_client_id
    }

    # Currently, we are not using the federated identity.
    # oauth = var.cognito_federation_enabled ? {
    #   domain          = "${var.cognito_federation_domain}.auth.${data.aws_region.current.name}.amazoncognito.com"
    #   redirectSignIn  = var.redirect_sign_in
    #   redirectSignOut = "https://${var.published_domain}"
    #   Scopes = ["email", "openid"]
    #   responseType    = "code"
    # } : null

    aws_appsync_graphqlEndpoint    = var.graphql_api_url
    aws_appsync_region             = data.aws_region.current.name
    aws_appsync_authenticationType = "AMAZON_COGNITO_USER_POOLS"

    config = {
      #
      # auth_federated_provider = var.cognito_federation_enabled ? {
      #   auto_redirect = var.cognito_federation_auto_redirect
      #   custom        = true
      #   name          = var.cognito_federation_custom_provider_name
      # } : null

      rag_enabled                  = var.rag_enabled
      cross_encoders_enabled       = length(var.cross_encoder_models) > 0
      sagemaker_embeddings_enabled = length(local.sagemaker_embedding_models) > 0
      # default_embeddings_model     = length(var.embeddings_models) > 0 ? var.default_embeddings_model : null
      default_embeddings_model     = "bedrock::1024::cohere.embed-multilingual-v3"  # Fixed for simplicity.
      # default_cross_encoder_model  = length(var.cross_encoder_models) > 0 ? var.default_cross_encoder_model : null
      default_cross_encoder_model  = "sagemaker::cross-encoder/ms-marco-MiniLM-L12-v2" # Fixed for simplicity.
      privateWebsite               = var.private_website
    }
  })
}

# S3에 파일 업로드
resource "aws_s3_object" "aws_exports" {
  bucket = aws_s3_bucket.website.id
  key    = "aws-exports.json"
  source = local_file.aws_exports.filename
  content_type = "application/json"
  depends_on = [local_file.aws_exports]
}

resource "aws_s3_bucket_cors_configuration" "chatbot_files_bucket_cors" {
  bucket = var.chatbot_files_bucket_name

  cors_rule {
    allowed_methods = ["GET", "PUT", "POST", "DELETE"]
    allowed_origins = ["*"]
    allowed_headers = ["*"]
    expose_headers = [
      "x-amz-server-side-encryption",
      "x-amz-request-id",
      "x-amz-id-2",
      "ETag"
    ]
    max_age_seconds = 3000
  }
}

################################
# React.js 프론트엔드 배포
################################

locals {
  frontend_app_path = "${path.module}/react-app"
  mime_types = {
    ".html" = "text/html"
    ".css"  = "text/css"
    ".js"   = "application/javascript"
    ".json" = "application/json"
    ".png"  = "image/png"
    ".jpg"  = "image/jpeg"
    ".gif"  = "image/gif"
    ".svg"  = "image/svg+xml"
    ".ico"  = "image/x-icon"
  }
}

resource "null_resource" "build_frontend" {
  triggers = {
    # always_run = timestamp()
    source_code_hash = filemd5("${local.frontend_app_path}/package.json")  # 특정 파일 변경 시 실행
  }

  provisioner "local-exec" {
    working_dir = local.frontend_app_path
    command = <<-EOT
      # Node.js 18 환경 확인
      if ! command -v node &> /dev/null; then
        echo "Node.js is not installed"
        exit 1
      fi

      # 의존성 설치 및 빌드
      npm ci
      npm run build
      aws s3 sync dist s3://${aws_s3_bucket.website.id} --delete
      aws cloudfront create-invalidation --distribution-id ${aws_cloudfront_distribution.website.id} --paths "/*"
    EOT
  }

  depends_on = [aws_cloudfront_distribution.website]
}

# 빌드된 파일 목록을 가져오는 null_resource
# resource "null_resource" "get_built_files" {
#   depends_on = [null_resource.build_frontend]
#
#   triggers = {
#     build_number = null_resource.build_frontend.id
#   }
#
#   # 빌드된 파일 목록을 로컬 파일로 저장
#   provisioner "local-exec" {
#     command = "find ${local.frontend_app_path}/dist -type f -printf '%P\n' > ${path.module}/built_files.txt"
#   }
# }

# S3에 빌드된 파일들을 업로드
# TODO: 여기를 확인할 것
# resource "aws_s3_object" "frontend_app" {
#   for_each = fileset("${local.frontend_app_path}/dist", "**/*")
#
#   bucket = aws_s3_bucket.website.id
#   key    = each.value
#   source = "${local.frontend_app_path}/dist/${each.value}"
#
#   # content type 설정
#   content_type = lookup(local.mime_types, regex("\\.[^.]+$", each.value), null)
#
#   # 캐시 제어 설정
#   cache_control = "max-age=3600"
#
#   # CloudFront 배포가 있는 경우, CloudFront 무효화를 위한 etag 설정
#   etag = fileexists("${local.frontend_app_path}/dist/${each.value}") ? filemd5("${local.frontend_app_path}/dist/${each.value}") : null
#
#   # 빌드가 완료된 후에 실행되도록 의존성 설정
#   depends_on = [null_resource.build_and_deploy]
# }

# CloudFront 무효화 (CloudFront 배포가 있는 경우에만)
# resource "null_resource" "invalidate_cloudfront" {
#   triggers = {
#     # 파일이 변경될 때마다 무효화 실행
#     website_files = join(",", [for file in aws_s3_object.frontend_app : file.etag])
#     exports_files = join(",", [for file in aws_s3_object.frontend_app : file.etag])
#   }
#
#   provisioner "local-exec" {
#     command = <<-EOT
#       aws cloudfront create-invalidation \
#         --distribution-id ${aws_cloudfront_distribution.website.id} \
#         --paths "/*"
#     EOT
#   }
#
#   depends_on = [
#     aws_s3_object.frontend_app,
#     aws_s3_object.aws_exports,
#     aws_cloudfront_distribution.website
#   ]
# }
