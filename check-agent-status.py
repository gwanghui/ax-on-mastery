#!/usr/bin/env python3
"""
Check recent agent invocation status for agentic_rag and opendart_agent
"""
import boto3
from datetime import datetime, timedelta

# AgentCore Runtime region
AGENTCORE_REGION = "us-west-2"

# Agent IDs (actual UUIDs from DynamoDB)
AGENTS = {
    "agentic_rag": "1ea83d53_6b2c_41a4_a964_ddd22e83c2fa",
    "opendart_agent": "e39aba45_1f6b_4ae9_9262_b8f76a6d13d2"
}

logs_client = boto3.client('logs', region_name=AGENTCORE_REGION)

def check_agent_logs(agent_name, agent_id):
    """Check recent logs for an agent"""
    log_group = f"/aws/bedrock-agentcore/runtime/agent-{agent_id}"
    
    print(f"\n{'='*60}")
    print(f"Agent: {agent_name} ({agent_id})")
    print(f"{'='*60}")
    
    try:
        # Get logs from last 10 minutes
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(minutes=10)
        
        response = logs_client.filter_log_events(
            logGroupName=log_group,
            startTime=int(start_time.timestamp() * 1000),
            endTime=int(end_time.timestamp() * 1000),
            limit=20  # Only get last 20 events
        )
        
        events = response.get('events', [])
        
        if not events:
            print("❌ No recent logs found (last 10 minutes)")
            return
        
        print(f"✅ Found {len(events)} recent log events")
        
        # Check for errors
        has_marketplace_error = False
        has_success = False
        
        for event in events:
            message = event['message']
            timestamp = datetime.fromtimestamp(event['timestamp'] / 1000)
            
            if 'aws-marketplace' in message.lower() or 'accessdenied' in message.lower():
                has_marketplace_error = True
                print(f"\n⚠️  Marketplace Error at {timestamp}:")
                print(f"   {message[:200]}")
            
            if 'successfully' in message.lower() or 'completed' in message.lower():
                has_success = True
                print(f"\n✅ Success at {timestamp}:")
                print(f"   {message[:200]}")
        
        # Summary
        if has_marketplace_error:
            print("\n🔴 STATUS: Still has Marketplace permission errors")
        elif has_success:
            print("\n🟢 STATUS: Working correctly")
        else:
            print("\n🟡 STATUS: No clear success or error in recent logs")
            
    except logs_client.exceptions.ResourceNotFoundException:
        print(f"❌ Log group not found: {log_group}")
    except Exception as e:
        print(f"❌ Error: {str(e)}")

# Check both agents
for agent_name, agent_id in AGENTS.items():
    check_agent_logs(agent_name, agent_id)

print(f"\n{'='*60}")
print("Summary:")
print("- If you see Marketplace errors: IAM credentials haven't refreshed yet")
print("- If you see success: Agent is working correctly")
print("- Try invoking the agents again to generate fresh logs")
print(f"{'='*60}\n")
