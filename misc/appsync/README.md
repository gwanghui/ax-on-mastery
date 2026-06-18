```bash
aws appsync get-graphql-api --api-id g5fs37jypfgutpv4o3c636h53a --region ap-northeast-2
```

```json
{
    "graphqlApi": {
        "name": "ChatbotGraphqlApi",
        "apiId": "g5fs37jypfgutpv4o3c636h53a",
        "authenticationType": "AMAZON_COGNITO_USER_POOLS",
        "logConfig": {
            "fieldLogLevel": "INFO",
            "cloudWatchLogsRoleArn": "arn:aws:iam::058384207838:role/AxOnMasteryStack-ChatBotApiapiLoggingRoleD60CA740-8ikwYsOhBKvL",
            "excludeVerboseContent": false
        },
        "userPoolConfig": {
            "userPoolId": "ap-northeast-2_SXAeHKiMI",
            "awsRegion": "ap-northeast-2",
            "defaultAction": "ALLOW"
        },
        "arn": "arn:aws:appsync:ap-northeast-2:058384207838:apis/g5fs37jypfgutpv4o3c636h53a",
        "uris": {
            "REALTIME": "wss://w4jfmza7rzhudea5m4evq2vucu.appsync-realtime-api.ap-northeast-2.amazonaws.com/graphql",
            "GRAPHQL": "https://w4jfmza7rzhudea5m4evq2vucu.appsync-api.ap-northeast-2.amazonaws.com/graphql"
        },
        "tags": {},
        "additionalAuthenticationProviders": [
            {
                "authenticationType": "AWS_IAM"
            }
        ],
        "xrayEnabled": true,
        "wafWebAclArn": "arn:aws:wafv2:ap-northeast-2:058384207838:regional/webacl/WafAppsync/5b610631-8040-4bde-9cc9-4eaf190a32d2",
        "dns": {
            "REALTIME": "w4jfmza7rzhudea5m4evq2vucu.appsync-realtime-api.ap-northeast-2.amazonaws.com",
            "GRAPHQL": "w4jfmza7rzhudea5m4evq2vucu.appsync-api.ap-northeast-2.amazonaws.com"
        },
        "visibility": "GLOBAL",
        "apiType": "GRAPHQL",
        "owner": "058384207838",
        "introspectionConfig": "DISABLED",
        "queryDepthLimit": 0,
        "resolverCountLimit": 0
    }
}
```