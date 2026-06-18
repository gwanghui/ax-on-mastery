#!/bin/bash

# Create an OpenID Connect (OIDC) identity provider for the GitHub token.
# Thumbprint is the SHA-1 hash of the public key used to sign the JWT token and can be used as it is now below.
aws iam create-open-id-connect-provider --url https://token.actions.githubusercontent.com --client-id-list sts.amazonaws.com --thumbprint-list "d89e3bd43d5d909b47a18977aa9d5ce36cee184c"

# Acquire AWS Account ID dynamically.
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query "Account" --output text)

# Store "Trust Relationship" policy in a variable.
# If you need to utilize other GitHub repositories, modify the "StringLike" condition accordingly.
TRUST_POLICY=$(cat <<EOF
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Principal": {
                "Federated": "arn:aws:iam::${AWS_ACCOUNT_ID}:oidc-provider/token.actions.githubusercontent.com"
            },
            "Action": "sts:AssumeRoleWithWebIdentity",
            "Condition": {
                "StringEquals": {
                    "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
                },
                "StringLike": {
                    "token.actions.githubusercontent.com:sub": "repo:AXonMastery/*:*"
                }
            }
        }
    ]
}
EOF
)

# Create a role.
aws iam create-role --role-name GitHubOIDCRole --assume-role-policy-document "$TRUST_POLICY"

# Finally, attach the AWS managed policy "AdministratorAccess" to the role.
# (Note) This is a demonstration. Please attach the minimum required policy for your use case.
aws iam attach-role-policy --role-name GitHubOIDCRole --policy-arn arn:aws:iam::aws:policy/AdministratorAccess

# (주의) 필요 시 CDK Bootstrap을 실행해야 합니다.
# (Note) You need to run CDK Bootstrap if necessary.
# (예) (CloudShell에서) cdk bootstrap aws://<AWS_ACCOUNT_ID>/ap-northeast-2
# (예) (로컬 리포에서, Docker 구동 필요) npm run cdk bootstrap aws://<AWS_ACCOUNT_ID>/ap-northeast-2
