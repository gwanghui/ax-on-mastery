I'll create a CloudFormation template that automates the creation of all the resources mentioned in section 6 of the notebook: S3 Bucket, OpenSearch Domain, Lambda Function, and Step Functions state machine.

Here's a CloudFormation template that replaces the manual setup:

```yaml
AWSTemplateFormatVersion: '2010-09-09'
Description: 'CloudFormation template for creating ingest pipeline resources'

Parameters:
  Username:
    Type: String
    Default: admin
    Description: Username for OpenSearch
  
  Password:
    Type: String
    NoEcho: true
    Description: Password for OpenSearch
    MinLength: 8
    ConstraintDescription: Password must be at least 8 characters

  IndexName:
    Type: String
    Default: ingest-index
    Description: Name of the OpenSearch index

Resources:
  # S3 Bucket
  S3Bucket:
    Type: AWS::S3::Bucket
    Properties:
      BucketName: !Sub "ax-on-mastery-${AWS::AccountId}"
      VersioningConfiguration:
        Status: Enabled
      BucketEncryption:
        ServerSideEncryptionConfiguration:
          - ServerSideEncryptionByDefault:
              SSEAlgorithm: AES256
  
  # OpenSearch Domain
  OpenSearchDomain:
    Type: AWS::OpenSearchService::Domain
    Properties:
      DomainName: !Sub "ax-on-mastery-${AWS::AccountId}"
      EngineVersion: "OpenSearch_2.11"
      ClusterConfig:
        InstanceType: "t3.small.search"
        InstanceCount: 1
        DedicatedMasterEnabled: false
      EBSOptions:
        EBSEnabled: true
        VolumeSize: 10
        VolumeType: "gp3"
      NodeToNodeEncryptionOptions:
        Enabled: true
      EncryptionAtRestOptions:
        Enabled: true
      DomainEndpointOptions:
        EnforceHTTPS: true
      AdvancedSecurityOptions:
        Enabled: true
        InternalUserDatabaseEnabled: true
        MasterUserOptions:
          MasterUserName: !Ref Username
          MasterUserPassword: !Ref Password
      AccessPolicies:
        Version: "2012-10-17"
        Statement:
          - Effect: "Allow"
            Principal:
              AWS: !Sub "arn:aws:iam::${AWS::AccountId}:root"
            Action: "es:*"
            Resource: !Sub "arn:aws:es:${AWS::Region}:${AWS::AccountId}:domain/ax-on-mastery-${AWS::AccountId}/*"

  # Lambda Execution Role
  LambdaExecutionRole:
    Type: AWS::IAM::Role
    Properties:
      AssumeRolePolicyDocument:
        Version: '2012-10-17'
        Statement:
          - Effect: Allow
            Principal:
              Service: lambda.amazonaws.com
            Action: sts:AssumeRole
      ManagedPolicyArns:
        - arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
      Policies:
        - PolicyName: S3AndBedrockAccess
          PolicyDocument:
            Version: '2012-10-17'
            Statement:
              - Effect: Allow
                Action:
                  - s3:GetObject
                  - s3:ListBucket
                Resource: 
                  - !GetAtt S3Bucket.Arn
                  - !Sub "${S3Bucket.Arn}/*"
              - Effect: Allow
                Action:
                  - bedrock:InvokeModel
                Resource: "*"

  # Lambda Layer
  LambdaLayer:
    Type: AWS::Lambda::LayerVersion
    Properties:
      CompatibleRuntimes:
        - python3.12
      Content:
        S3Bucket: aws-ml-blog
        S3Key: artifacts/Build-document-QA-bots-with-RAG/langchain_layer.zip
      Description: Layer containing LangChain and related dependencies
      LayerName: langchain-layer

  # Lambda Function
  LambdaFunction:
    Type: AWS::Lambda::Function
    Properties:
      FunctionName: !Sub "ax-on-mastery-${AWS::AccountId}"
      Handler: index.lambda_handler
      Role: !GetAtt LambdaExecutionRole.Arn
      Runtime: python3.12
      Timeout: 300
      MemorySize: 1024
      Layers:
        - !Ref LambdaLayer
      Environment:
        Variables:
          S3_BUCKET: !Ref S3Bucket
          INDEX_NAME: !Ref IndexName
          OPENSEARCH_HOST: !Sub "https://${OpenSearchDomain.DomainEndpoint}"
          OPENSEARCH_USER: !Ref Username
          OPENSEARCH_PASS: !Ref Password
      Code:
        ZipFile: |
          import os
          import boto3
          import json
          import requests
          from tqdm import tqdm
          from langchain_aws import BedrockEmbeddings
          from langchain.text_splitter import RecursiveCharacterTextSplitter

          s3 = boto3.client('s3')
          bedrock_client = boto3.client("bedrock-runtime", region_name="us-west-2")
          bedrock_embeddings = BedrockEmbeddings(model_id="amazon.titan-embed-text-v2:0", client=bedrock_client)

          S3_BUCKET = os.environ['S3_BUCKET']
          INDEX_NAME = os.environ['INDEX_NAME']
          OPENSEARCH_HOST = os.environ['OPENSEARCH_HOST']
          OPENSEARCH_USER = os.environ['OPENSEARCH_USER']
          OPENSEARCH_PASS = os.environ['OPENSEARCH_PASS']

          text_splitter = RecursiveCharacterTextSplitter(
              chunk_size=1000,
              chunk_overlap=200,
              length_function=len,
              separators=["\n\n", "\n", " "]
          )

          def generate_embedding(input_text):
              return bedrock_embeddings.embed_query(input_text)

          def split_text(document):
              return text_splitter.split_text(document)

          def bulk_index_documents(documents, index_name, opensearch_url, username, password, batch_size=100):
              headers = {
                  'Content-Type': 'application/json'
              }

              # Process documents in batches
              for i in range(0, len(documents), batch_size):
                  batch = documents[i:i+batch_size]
                  bulk_data = []

                  # Create bulk request body
                  for doc in batch:
                      # The action/metadata line
                      action = {"index": {"_index": index_name}}
                      bulk_data.append(json.dumps(action))

                      # The document data line
                      bulk_data.append(json.dumps(doc))

                  # Join with newlines and add final newline
                  bulk_body = "\n".join(bulk_data) + "\n"

                  # Make the bulk request
                  try:
                      response = requests.post(
                          f"{opensearch_url}/_bulk",
                          headers=headers,
                          data=bulk_body,
                          auth=(username, password),
                          verify=True
                      )

                      if response.status_code >= 400:
                          print(f"Error in batch starting at document {i}: {response.text}")

                  except Exception as e:
                      print(f"Exception in batch starting at document {i}: {str(e)}")

              print("Bulk indexing complete")

          def lambda_handler(event, context):
              response = s3.list_objects(Bucket=S3_BUCKET)

              for object in response['Contents']:
                  print(object['Key'])
                  res = s3.get_object(Bucket=S3_BUCKET, Key=object['Key'])
                  document = res['Body'].read().decode('utf-8')
                  chunks = split_text(document)
                  print(f"Total chunks: {len(chunks)}")
                  
                  docs = [
                      {
                          "chunk": chunk,
                          "embedding": generate_embedding(chunk),
                          "metadata": {
                              "source": object['Key']
                          }
                      }
                      for chunk in chunks
                  ]

                  bulk_index_documents(docs, INDEX_NAME, OPENSEARCH_HOST, OPENSEARCH_USER, OPENSEARCH_PASS)

              return {
                  'statusCode': 200,
                  'body': "Processing complete"
              }

  # Step Functions Role
  StepFunctionsExecutionRole:
    Type: AWS::IAM::Role
    Properties:
      AssumeRolePolicyDocument:
        Version: '2012-10-17'
        Statement:
          - Effect: Allow
            Principal:
              Service: states.amazonaws.com
            Action: sts:AssumeRole
      Policies:
        - PolicyName: LambdaInvoke
          PolicyDocument:
            Version: '2012-10-17'
            Statement:
              - Effect: Allow
                Action:
                  - lambda:InvokeFunction
                Resource: !GetAtt LambdaFunction.Arn

  # Step Functions State Machine
  StepFunctionsStateMachine:
    Type: AWS::StepFunctions::StateMachine
    Properties:
      StateMachineName: !Sub "ax-on-mastery-${AWS::AccountId}"
      RoleArn: !GetAtt StepFunctionsExecutionRole.Arn
      Definition:
        Comment: "Ingest Pipeline State Machine"
        StartAt: "ProcessDocuments"
        States:
          ProcessDocuments:
            Type: "Task"
            Resource: !GetAtt LambdaFunction.Arn
            End: true

Outputs:
  S3BucketName:
    Description: "Name of the S3 bucket"
    Value: !Ref S3Bucket
  
  OpenSearchDashboardUrl:
    Description: "URL for the OpenSearch Dashboard"
    Value: !Sub "https://${OpenSearchDomain.DomainEndpoint}/_dashboards/"
  
  LambdaFunctionArn:
    Description: "ARN of the Lambda function"
    Value: !GetAtt LambdaFunction.Arn
  
  StepFunctionsStateMachineArn:
    Description: "ARN of the Step Functions state machine"
    Value: !Ref StepFunctionsStateMachine
  
  IndexMapping:
    Description: "JSON to use for OpenSearch index mapping"
    Value: |
      {
        "properties": {
          "chunk": {
            "type": "text"
          },
          "metadata": {
            "type": "object",
            "properties": {
              "source": {
                "type": "keyword"
              }
            }
          },
          "embedding": {
            "dimension": 1024,
            "method": {
              "engine": "nmslib",
              "space_type": "cosinesimil",
              "name": "hnsw",
              "parameters": {}
            },
            "type": "knn_vector"
          }
        }
      }
```

This CloudFormation template:

1. Creates an S3 bucket with the name `ax-on-mastery-<account-id>`
2. Deploys an OpenSearch domain with necessary configurations
3. Creates a Lambda function with:
    - Environment variables for configuration
    - The ingest pipeline code
    - Access to S3 and Bedrock
    - The LangChain layer reference
4. Sets up a Step Functions state machine that triggers the Lambda function

After deploying this template, you'll need to:

1. Configure the OpenSearch index using the index mapping provided in the output
2. Upload documents to the S3 bucket
3. Run the Step Functions state machine to process the documents

The template also provides outputs with important resource information, including the index mapping JSON that needs to be manually added to OpenSearch, as the CloudFormation doesn't directly support setting up the index schema.
