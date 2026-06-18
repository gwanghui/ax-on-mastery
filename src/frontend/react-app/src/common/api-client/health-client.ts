import { generateClient } from "aws-amplify/api";
import { GraphQLQuery, GraphQLResult } from "@aws-amplify/api";
import { checkHealth } from "../../graphql/queries";
import { CheckHealthQuery } from "../../API";

const client = generateClient();

export class HealthClient {
  async health(): Promise<GraphQLResult<GraphQLQuery<CheckHealthQuery>>> {
    const result = await client.graphql<GraphQLQuery<CheckHealthQuery>>({
      query: checkHealth,
    });
    return result;
  }
}
