import { generateClient } from "aws-amplify/api";
import { GraphQLResult } from "@aws-amplify/api";
import { performSemanticSearch } from "../../graphql/queries";
import { PerformSemanticSearchQuery } from "../../API";

const client = generateClient();

export class SemanticSearchClient {
  async query(
    workspaceId: string,
    query: string
  ): Promise<GraphQLResult<PerformSemanticSearchQuery>> {
    return client.graphql({
      query: performSemanticSearch,
      variables: { input: { workspaceId, query } },
    });
  }
}
