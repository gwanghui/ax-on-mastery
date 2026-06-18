#!/bin/bash

set -e

# Check if AWS_REGION or AWS_DEFAULT_REGION is set.
if [ -z "$AWS_REGION" ] && [ -z "$AWS_DEFAULT_REGION" ]; then
    echo "Error: AWS_REGION or AWS_DEFAULT_REGION must be set."
    exit 1
fi

AWS_REGION=${AWS_REGION:-$AWS_DEFAULT_REGION}
echo "Using AWS region: ${AWS_REGION}"

process_certificate() {
  local CA_ARN=$1

  # 1. Generate a certificate signing request (CSR).
  aws acm-pca get-certificate-authority-csr --region ${AWS_REGION} \
       --certificate-authority-arn ${CA_ARN} \
       --output text > ca.csr

  # 2. View and verify the contents of the CSR.
  openssl req -text -noout -verify -in ca.csr

  # 3. Issue a Root CA certificate.
  export CERTIFICATE_ARN=`aws acm-pca issue-certificate --region ${AWS_REGION} --certificate-authority-arn ${CA_ARN} --csr fileb://ca.csr --signing-algorithm SHA256WITHRSA --template-arn arn:aws:acm-pca:::template/RootCACertificate/V1 --validity Value=3650,Type=DAYS | jq --raw-output .CertificateArn`
  echo $CERTIFICATE_ARN

  # 4. Get the Root CA certificate.
  aws acm-pca get-certificate --region ${AWS_REGION} \
    --certificate-authority-arn ${CA_ARN} \
    --certificate-arn ${CERTIFICATE_ARN} \
    --output text > cert.pem

  # 5. View the certificate information with OpenSSL.
  openssl x509 -in cert.pem -text -noout

  # 6. Import the Root CA certificate into the CA.
  aws acm-pca import-certificate-authority-certificate --region ${AWS_REGION} \
       --certificate-authority-arn ${CA_ARN} \
       --certificate fileb://cert.pem

  # 7. Check the status of the private CA. Confirm it's ACTIVE.
  aws acm-pca describe-certificate-authority --region ${AWS_REGION} \
    --certificate-authority-arn ${CA_ARN} \
    --output json --no-cli-pager
}

# Check if the PCA is already there.
# If that is the case, the skip creating the PCA.
# List all certificate authorities.
authorities=$(aws acm-pca list-certificate-authorities --region ${AWS_REGION} --output json)
# Loop through each certificate authority
for row in $(echo "${authorities}" | jq -r '.CertificateAuthorities[] | @base64'); do
    _jq() {
        echo ${row} | base64 --decode | jq -r ${1}
    }

    arn=$(_jq '.Arn')

    # Get the tags for the current certificate authority
    tags=$(aws acm-pca list-tags --certificate-authority-arn ${arn} --region ${AWS_REGION} --output json)

    # Check if the "Name" tag is "AwsProservePCA"
    if echo "${tags}" | jq -e ' .Tags[] | select(.Key=="Name" and .Value=="AwsProservePCA")' > /dev/null; then
        # If the tag matches, print the certificate authority
        echo ${row} | base64 --decode

        # Set the found CA_ARN.
        export CA_ARN=$arn
    fi
done

# If CA_ARN is not set, create a new PCA.
if [ -z "$CA_ARN" ]; then
    echo "Private CA is not found. Creating a new one..."
    # 1. Create Private Certificate Authority.
    export CA_ARN=`aws acm-pca create-certificate-authority --region ${AWS_REGION} --certificate-authority-configuration file://ca-config.txt --revocation-configuration file://ocsp-config.txt --certificate-authority-type "ROOT" --idempotency-token 01234567 --tags Key=Name,Value=AwsProservePCA | jq --raw-output .CertificateAuthorityArn`
    echo $CA_ARN

    echo "Created PCA with ARN: ${CA_ARN}"

    # Wait for the PCA to become ACTIVE.
    STATUS=""
    while [ "$STATUS" != "PENDING_CERTIFICATE" ]; do
      # Ge the current status of the PCA.
      STATUS=$(aws acm-pca describe-certificate-authority --region ${AWS_REGION} --certificate-authority-arn ${CA_ARN} --query "CertificateAuthority.Status" --output text)

      if [ "$STATUS" != "PENDING_CERTIFICATE" ]; then
        echo "Private CA is not yet ready to install its root CA certificate. Waiting for 5 seconds..."
        sleep 5
      fi
    done
    echo "Private CA is ready to go to install root CA certificate."

    process_certificate "${CA_ARN}"
else
    echo ""
    echo "Private CA is already there with ARN: ${CA_ARN}. Skipping PCA creation."

    # Get the current status of the PCA.
    STATUS=$(aws acm-pca describe-certificate-authority --region ${AWS_REGION} --certificate-authority-arn ${CA_ARN} --query "CertificateAuthority.Status" --output text)
    # Check if STATUS is PENDING_CERTIFICATE.
    if [ "$STATUS" = "PENDING_CERTIFICATE" ]; then
        echo "Private CA is waiting to be installed with a CA certificate. Generating one and installing it..."
        process_certificate "${CA_ARN}"
        echo "CA certificate is installed into private CA=[${CA_ARN}]."
    fi
fi

# ACM 인증서 요청
CERTIFICATE_ARN=$(aws acm request-certificate --region ${AWS_REGION} --domain-name "*.example.com" --subject-alternative-names "*.api.example.com" --certificate-authority-arn "${CA_ARN}" --tags Key=Environment,Value="Production" --output json | jq -r '.CertificateArn')
echo "ACM Certificate ARN: ${CERTIFICATE_ARN}"
