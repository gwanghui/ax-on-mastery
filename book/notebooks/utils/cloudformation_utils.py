import boto3

def get_cloudformation_output(stack_name, output_key, region="ap-northeast-2"):
    cf_client = boto3.client('cloudformation', region_name=region)
    response = cf_client.describe_stacks(StackName=stack_name)
    outputs = response['Stacks'][0].get('Outputs', [])
    for output in outputs:
        if output['OutputKey'] == output_key:
            return output['OutputValue']
    return None
