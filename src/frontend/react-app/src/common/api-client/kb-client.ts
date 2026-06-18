import { generateClient } from "aws-amplify/api";
import { GraphQLQuery, GraphQLResult } from "@aws-amplify/api";
import { listBedrockKnowledgeBases } from "../../graphql/queries";
import { ListBedrockKnowledgeBasesQuery } from "../../API";

const client = generateClient();

export class BedrockKBClient {
  async listKnowledgeBases(): Promise<
    GraphQLResult<GraphQLQuery<ListBedrockKnowledgeBasesQuery>>
  > {
    const result = await client.graphql<
      GraphQLQuery<ListBedrockKnowledgeBasesQuery>
    >({
      query: listBedrockKnowledgeBases,
    });
    return result;
  }
}
