import { generateClient } from "aws-amplify/api";
import { GraphQLQuery, GraphQLResult } from "@aws-amplify/api";
import { listChunkingStrategies, listParsingStrategies } from "../../graphql/queries";
import { ListChunkingStrategiesQuery, ListParsingStrategiesQuery } from "../../API";

const client = generateClient();

export class ChunksClient {
  async listChunkingStrategies(): Promise<
    GraphQLResult<GraphQLQuery<ListChunkingStrategiesQuery>>
  > {
    const result = await client.graphql<GraphQLQuery<ListChunkingStrategiesQuery>>({
      query: listChunkingStrategies,
    });
    return result;
  }

  async listParsingStrategies(): Promise<
    GraphQLResult<GraphQLQuery<ListParsingStrategiesQuery>>
  > {
    const result = await client.graphql<GraphQLQuery<ListParsingStrategiesQuery>>({
      query: listParsingStrategies,
    });
    return result;
  }
}
