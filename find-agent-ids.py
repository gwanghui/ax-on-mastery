#!/usr/bin/env python3
"""Find actual agent IDs from DynamoDB"""
import boto3

dynamodb = boto3.resource('dynamodb', region_name='ap-northeast-2')
table = dynamodb.Table('AxOnMasteryStack-AgentDeployerStackNestedStackAgentDeployerStackNestedStackResourceB22-1EVAHG6YDRAVR-AgentDeployerAgentsTableCFD7665D-IHO9KM6XUZ6I')

response = table.scan()
agents = response.get('Items', [])

print("\nDeployed Agents:")
print("="*60)
for agent in agents:
    agent_id = agent.get('agentId', 'N/A')
    agent_name = agent.get('agentName', 'N/A')
    status = agent.get('status', 'N/A')
    print(f"Name: {agent_name}")
    print(f"  ID: {agent_id}")
    print(f"  Status: {status}")
    print()
